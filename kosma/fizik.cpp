// Koşma eğitimi için çok iş parçacıklı MuJoCo adımlayıcı. Bir kontrol adımı (0,02 s) 10 fizik
// adımıdır; temas ve uçuş her fizik adımında (500 Hz) ölçülür.
#include <mujoco/mujoco.h>
#include <algorithm>
#include <atomic>
#include <condition_variable>
#include <functional>
#include <mutex>
#include <thread>
#include <vector>

constexpr int OLCUM = 13;
// robot başına ölçümler: 0-1 ayak temas oranı, 2-3 ayak ortalama düşey kuvveti (N), 4-5 tepe kuvvet,
// 6 süren uçuş (s), 7 bu adımda biten en uzun uçuş (s), 8 mekanik güç (W), 9-10 adım sonu teması,
// 11 tepe eklem hızı, 12 tam uçuşta geçen fizik adımı oranı

struct Havuz {
  std::vector<std::thread> isciler;
  std::mutex m;
  std::condition_variable basla, bitti;
  std::function<void(int)> is;
  std::atomic<int> sira{0};
  int n = 0, kalan = 0;
  long tur = 0;
  bool kapat = false;

  explicit Havuz(int k) {
    for (int t = 0; t < k; t++)
      isciler.emplace_back([this] {
        long gorulen = 0;
        while (true) {
          {
            std::unique_lock<std::mutex> l(m);
            basla.wait(l, [&] { return kapat || tur != gorulen; });
            if (kapat) return;
            gorulen = tur;
          }
          for (int i; (i = sira.fetch_add(8)) < n;)
            for (int j = i; j < n && j < i + 8; j++) is(j);
          std::lock_guard<std::mutex> l(m);
          if (--kalan == 0) bitti.notify_one();
        }
      });
  }
  void kos(int adet, std::function<void(int)> f) {
    std::unique_lock<std::mutex> l(m);
    is = std::move(f);
    n = adet;
    sira = 0;
    kalan = (int)isciler.size();
    tur++;
    basla.notify_all();
    bitti.wait(l, [&] { return kalan == 0; });
  }
  ~Havuz() {
    { std::lock_guard<std::mutex> l(m); kapat = true; }
    basla.notify_all();
    for (auto& t : isciler) t.join();
  }
};

struct Ortam {
  std::vector<mjModel*> m;
  std::vector<mjData*> d;
  std::vector<double> ucus;
  Havuz havuz;
  int n, zemin, ayak[2];
  Ortam(int n, int k) : ucus(n, 0.), havuz(k), n(n) {}
};

static void yaz(Ortam* o, int i, double* qpos, double* qvel, double* sensor, double* tork, double* govde) {
  const mjModel* m = o->m[i];
  mjData* d = o->d[i];
  mju_copy(qpos + i * m->nq, d->qpos, m->nq);
  mju_copy(qvel + i * m->nv, d->qvel, m->nv);
  mju_copy(sensor + i * m->nsensordata, d->sensordata, m->nsensordata);
  mju_copy(tork + i * m->nu, d->actuator_force, m->nu);
  mju_copy(govde + i * 9, d->xmat + 9, 9);
}

extern "C" {
Ortam* olustur(const char* mjb, int n, int is_parcacigi, int zemin, int sol, int sag) {
  mjModel* ana = mj_loadModel(mjb, nullptr);
  if (!ana) return nullptr;
  auto* o = new Ortam(n, is_parcacigi);
  o->zemin = zemin;
  o->ayak[0] = sol;
  o->ayak[1] = sag;
  for (int i = 0; i < n; i++) {
    o->m.push_back(mj_copyModel(nullptr, ana));
    o->d.push_back(mj_makeData(ana));
  }
  mj_deleteModel(ana);
  return o;
}
int durum_boyu(Ortam* o) { return mj_stateSize(o->m[0], mjSTATE_INTEGRATION); }
void durum_al(Ortam* o, int i, double* s) { mj_getState(o->m[i], o->d[i], s, mjSTATE_INTEGRATION); }
void durum_ver(Ortam* o, int i, const double* s) {
  mj_setState(o->m[i], o->d[i], s, mjSTATE_INTEGRATION);
  mj_forward(o->m[i], o->d[i]);
  o->ucus[i] = 0;
}
// Alan rastgeleleştirme: zemin sürtünmesi, motor kazancı, tork sınırı ve gövde kütlesi oranı
void degistir(Ortam* o, int i, double surtunme, const double* kp, double tork, double kutle, int govde) {
  mjModel* m = o->m[i];
  m->geom_friction[3 * o->zemin] = surtunme;
  for (int a = 0; a < m->nu; a++) {
    m->actuator_gainprm[a * mjNGAIN] = kp[a];
    m->actuator_biasprm[a * mjNBIAS + 1] = -kp[a];
    m->actuator_forcerange[2 * a] = -tork;
    m->actuator_forcerange[2 * a + 1] = tork;
  }
  m->body_mass[govde] *= kutle;
  for (int k = 0; k < 3; k++) m->body_inertia[3 * govde + k] *= kutle;
  mj_setConst(m, o->d[i]);
}
// itme: gövdeye bu adımda eklenen yatay hız (vx, vy)
void adim(Ortam* o, const double* ctrl, const double* itme, double* qpos, double* qvel, double* sensor,
          double* tork, double* govde, double* olcum) {
  o->havuz.kos(o->n, [=](int i) {
    const mjModel* m = o->m[i];
    mjData* d = o->d[i];
    double* q = olcum + OLCUM * i;
    mju_zero(q, OLCUM);
    mju_copy(d->ctrl, ctrl + i * m->nu, m->nu);
    d->qvel[0] += itme[2 * i];
    d->qvel[1] += itme[2 * i + 1];
    for (int k = 0; k < 10; k++) {
      mj_step(m, d);
      bool yer = false;
      double f[2] = {0, 0};
      int t[2] = {0, 0};
      for (int c = 0; c < d->ncon; c++) {
        const mjContact& s = d->contact[c];
        if (s.geom1 != o->zemin && s.geom2 != o->zemin) continue;
        yer = true;
        mjtNum w[6];
        mj_contactForce(m, d, c, w);
        for (int a = 0; a < 2; a++)
          if (s.geom1 == o->ayak[a] || s.geom2 == o->ayak[a]) { f[a] += w[0]; t[a] = 1; }
      }
      for (int a = 0; a < 2; a++) {
        q[a] += .1 * t[a];
        q[2 + a] += .1 * f[a];
        q[4 + a] = std::max(q[4 + a], (double)f[a]);
        q[9 + a] = t[a];
      }
      if (yer) { q[7] = std::max(q[7], o->ucus[i]); o->ucus[i] = 0; }
      else { o->ucus[i] += m->opt.timestep; q[12] += .1; }
      for (int a = 0; a < m->nu; a++) {
        double v = d->qvel[6 + a];
        q[8] += .1 * std::fabs(v * d->actuator_force[a]);
        q[11] = std::max(q[11], std::fabs(v));
      }
    }
    q[6] = o->ucus[i];
    yaz(o, i, qpos, qvel, sensor, tork, govde);
  });
}
void oku(Ortam* o, const int* idx, int k, double* qpos, double* qvel, double* sensor, double* tork, double* govde) {
  for (int j = 0; j < k; j++) yaz(o, idx[j], qpos, qvel, sensor, tork, govde);
}
}
