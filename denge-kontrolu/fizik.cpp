// Çok iş parçacıklı MuJoCo adımlayıcı: N robotu aynı anda 50 Hz kontrol adımı ilerletir.
// Fizik modeli değişmez; yalnızca eğitimde sürtünme ve kp çevresinde küçük rastgeleleştirme
// yapılabilsin diye `kopya_bas` ve sonrasındaki robotların kendi model kopyası vardır.
#include <mujoco/mujoco.h>
#include <atomic>
#include <condition_variable>
#include <cstring>
#include <functional>
#include <mutex>
#include <thread>
#include <vector>

struct Havuz {
  std::vector<std::thread> isciler;
  std::mutex m;
  std::condition_variable basla, bitti;
  std::function<void(int)> is;
  std::atomic<int> sira{0};
  int n = 0, kalan = 0;
  long tur = 0;
  bool kapat = false;

  void calis() {
    for (int i; (i = sira.fetch_add(8)) < n;)
      for (int j = i; j < n && j < i + 8; j++) is(j);
  }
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
          calis();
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
  mjModel* ana = nullptr;
  std::vector<mjModel*> m;
  std::vector<mjData*> d;
  Havuz havuz;
  int n, zemin, ayak[2];
  Ortam(int n, int k) : havuz(k), n(n) {}
};

static void yaz(Ortam* o, int i, double* qpos, double* qvel, double* sensor, double* tork,
                double* govde, unsigned char* temas) {
  const mjModel* m = o->m[i];
  mjData* d = o->d[i];
  mju_copy(qpos + i * m->nq, d->qpos, m->nq);
  mju_copy(qvel + i * m->nv, d->qvel, m->nv);
  mju_copy(sensor + i * m->nsensordata, d->sensordata, m->nsensordata);
  mju_copy(tork + i * m->nu, d->actuator_force, m->nu);
  mju_copy(govde + i * 12, d->xmat + 9, 9);
  mju_copy(govde + i * 12 + 9, d->xpos + 3, 3);
  temas[2 * i] = temas[2 * i + 1] = 0;
  for (int c = 0; c < d->ncon; c++)
    for (int a = 0; a < 2; a++)
      if ((d->contact[c].geom1 == o->zemin && d->contact[c].geom2 == o->ayak[a]) ||
          (d->contact[c].geom2 == o->zemin && d->contact[c].geom1 == o->ayak[a]))
        temas[2 * i + a] = 1;
}

extern "C" {
Ortam* olustur(const char* mjb, int n, int is_parcacigi, int zemin, int sol, int sag,
               int kopya_bas) {
  mjModel* ana = mj_loadModel(mjb, nullptr);
  if (!ana) return nullptr;
  auto* o = new Ortam(n, is_parcacigi);
  o->zemin = zemin;
  o->ayak[0] = sol;
  o->ayak[1] = sag;
  for (int i = 0; i < n; i++) {
    o->m.push_back(i < kopya_bas ? ana : mj_copyModel(nullptr, ana));
    o->d.push_back(mj_makeData(ana));
  }
  o->ana = ana;
  return o;
}
void sil(Ortam* o) {
  for (int i = 0; i < o->n; i++) { mj_deleteData(o->d[i]); if (o->m[i] != o->ana) mj_deleteModel(o->m[i]); }
  mj_deleteModel(o->ana);
  delete o;
}
int durum_boyu(Ortam* o) { return mj_stateSize(o->m[0], mjSTATE_INTEGRATION); }
void durum_al(Ortam* o, int i, double* s) { mj_getState(o->m[i], o->d[i], s, mjSTATE_INTEGRATION); }
void durum_ver(Ortam* o, int i, const double* s) {
  mj_setState(o->m[i], o->d[i], s, mjSTATE_INTEGRATION);
  mj_forward(o->m[i], o->d[i]);
}
void degistir(Ortam* o, int i, double surtunme, const double* kp) {
  mjModel* m = o->m[i];
  m->geom_friction[3 * o->zemin] = surtunme;
  for (int a = 0; a < m->nu; a++) {
    m->actuator_gainprm[a * mjNGAIN] = kp[a];
    m->actuator_biasprm[a * mjNBIAS + 1] = -kp[a];
  }
}
// kuvvet: robot başına (gövde kimliği, Fx, Fy, Fz)
void adim(Ortam* o, int alt_adim, const double* ctrl, const double* kuvvet, double* qpos,
          double* qvel, double* sensor, double* tork, double* govde, unsigned char* temas) {
  o->havuz.kos(o->n, [=](int i) {
    const mjModel* m = o->m[i];
    mjData* d = o->d[i];
    mju_copy(d->ctrl, ctrl + i * m->nu, m->nu);
    mju_zero(d->xfrc_applied, 6 * m->nbody);
    mju_copy(d->xfrc_applied + 6 * (int)kuvvet[4 * i], kuvvet + 4 * i + 1, 3);
    for (int k = 0; k < alt_adim; k++) mj_step(m, d);
    yaz(o, i, qpos, qvel, sensor, tork, govde, temas);
  });
}
// Verilen iki geometrinin dünya konumları (robot başına 6 sayı)
void geom_konum(Ortam* o, int a, int b, double* x) {
  for (int i = 0; i < o->n; i++) {
    mju_copy3(x + 6 * i, o->d[i]->geom_xpos + 3 * a);
    mju_copy3(x + 6 * i + 3, o->d[i]->geom_xpos + 3 * b);
  }
}
void oku(Ortam* o, const int* idx, int k, double* qpos, double* qvel, double* sensor, double* tork,
         double* govde, unsigned char* temas) {
  for (int j = 0; j < k; j++) yaz(o, idx[j], qpos, qvel, sensor, tork, govde, temas);
}
}
