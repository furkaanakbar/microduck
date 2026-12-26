// Toplu fiziğe ek: ayak konumu/yönü ve iki ayağın birbirine değmesi.
#include "../denge-kontrolu/fizik.cpp"

extern "C" void ayaklar(Ortam* o, int site_sol, int site_sag, double* yer, double* eksen,
                        unsigned char* carpisma) {
  const int s[2] = {site_sol, site_sag};
  for (int i = 0; i < o->n; i++) {
    mjData* d = o->d[i];
    for (int a = 0; a < 2; a++) {
      mju_copy(yer + 6 * i + 3 * a, d->site_xpos + 3 * s[a], 3);
      mju_copy(eksen + 18 * i + 9 * a, d->site_xmat + 9 * s[a], 9);
    }
    carpisma[i] = 0;
    for (int c = 0; c < d->ncon; c++)
      if (d->contact[c].geom1 != o->zemin && d->contact[c].geom2 != o->zemin) carpisma[i] = 1;
  }
}
