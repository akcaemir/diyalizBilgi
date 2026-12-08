// =============================================================================
// Bekleme salonu TV ekranı
//
// Her 3 saniyede bir /api/tv okunur (tv.py bunu ana sunucuya aktarır).
// Sunucu ne göstereceğimizi söyler:
//   "kapali"  -> mesai dışı ekranı
//   "bekleme" -> mesai içi ama açık personel oturumu yok (KVKK: liste gizli)
//   "canli"   -> hasta listesi slaytlar halinde döner
// İsimler sunucuda maskelenmiş gelir.
// =============================================================================

const YENILEME_MS = 3000;          // sunucudan veri çekme aralığı
const SAYFA_BASINA_HASTA = 5;      // bir slaytta en fazla kaç hasta
const BOS_SLAYT_SN = 4;            // hasta olmayan slayt ekranda kaç saniye kalır
const HASTA_BASINA_SN = 5;         // her hasta için slayta eklenen süre
const EN_UZUN_SLAYT_SN = 25;
const BAGLANTI_HATA_SINIRI = 3;    // üst üste bu kadar hata olursa bekleme ekranına geç

// Hasta durumu (veritabanındaki STATU) -> TV'de nasıl görüneceği.
// Sıra önemli: aynı slayttaki hastalar bu sıraya göre dizilir.
const DURUMLAR = {
  BEKLEMEDE:         { slayt: 'BEKLEME', yazi: 'Bekleme Salonunda', rozet: 'badge-blue' },
  ODAYA_CAGRILDI:    { slayt: 'BEKLEME', yazi: 'Hazırlık Odasına Geçiniz', rozet: 'badge-blue',
                       satir: 'calling-urgent-active', not: 'Lütfen Diyaliz Hazırlık Odasına Geçiniz.' },
  KATETER_TAKILIYOR: { slayt: 'BEKLEME', yazi: 'Kateter Hazırlığı', rozet: 'badge-teal' },
  YAKINI_CAGRILIYOR: { slayt: 'BEKLEME', yazi: 'Hasta Yakını Çağrısı (Danışma)', rozet: 'badge-family-call',
                       satir: 'family-call-active', not: 'Hasta Yakınının Danışmaya Uğraması Rica Olunur.' },
  BAGLANDI:          { slayt: 'DIYALIZ', yazi: 'Seans Devam Ediyor', rozet: 'badge-purple' },
  TEDAVI_SURUYOR:    { slayt: 'DIYALIZ', yazi: 'Seans Devam Ediyor', rozet: 'badge-purple' },
  AYRILDI:           { slayt: 'CIKIS', yazi: 'Dinlenme & Tansiyon Kontrolü', rozet: 'badge-teal',
                       not: 'Diyaliz tamamlandı. Hastamız dinlenme alanında tansiyon ve pansuman takibindedir.' },
  TAMAMLANDI:        { slayt: 'CIKIS', yazi: 'Seans Tamamlandı', rozet: 'badge-green' },
  TABURCU:           { slayt: 'CIKIS', yazi: 'Seans Tamamlandı', rozet: 'badge-green' },
  YARIDA_KALDI:      { slayt: 'CIKIS', yazi: 'Hekim Kararıyla Erken Durdurma', rozet: 'badge-soft-amber',
                       satir: 'aborted-active' },
};
const DURUM_SIRASI = Object.keys(DURUMLAR);

const SLAYT_GRUPLARI = [
  { grup: 'BEKLEME', baslik: '1. BEKLEME & ÇAĞRI LİSTESİ', sinif: 'banner-waiting',
    ikon: '<path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 8v4l3 3m6-3a9 9 0 11-18 0 9 9 0 0118 0z"></path>' },
  { grup: 'DIYALIZ', baslik: '2. DİYALİZ SEANSI DEVAM EDENLER', sinif: 'banner-dialysis',
    ikon: '<path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M13 10V3L4 14h7v7l9-11h-7z"></path>' },
  { grup: 'CIKIS', baslik: '3. SEANSI TAMAMLANANLAR', sinif: 'banner-discharge',
    ikon: '<path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z"></path>' },
];

// --- Ekran durumu ---
let slaytlar = [];          // [{grup, baslik, sinif, ikon, hastalar, toplam, sayfa, sayfaSayisi}]
let aktifSlayt = 0;
let kalanSaniye = 0;
let sonVeri = '';           // aynı veri gelirse ekranı yeniden çizme
let ardisikHata = 0;
let aktifMod = 'bekleme';

const $ = (id) => document.getElementById(id);

// =============================================================================
// EKRAN MODU (kapali / bekleme / canli)
// =============================================================================
// Hangi bölümün görüneceğini tv.css body sınıfına göre seçer
const MOD_SINIFI = { kapali: 'tv-mode-offduty', bekleme: 'tv-mode-standby', canli: 'tv-mode-live' };

function ekranModunuAyarla(mod) {
  aktifMod = mod;
  document.body.className = MOD_SINIFI[mod];
}

// =============================================================================
// VERİ
// =============================================================================
async function veriyiYenile() {
  try {
    const cevap = await fetch('/api/tv', { cache: 'no-store' });
    if (!cevap.ok) throw new Error(`HTTP ${cevap.status}`);
    const veri = await cevap.json();
    ardisikHata = 0;
    veriyiGoster(veri);
  } catch (hata) {
    ardisikHata++;
    console.warn('Sunucuya ulaşılamadı:', hata.message);
    if (ardisikHata >= BAGLANTI_HATA_SINIRI) {
      sonVeri = '';
      ekranModunuAyarla('bekleme');
    }
  }
}

function veriyiGoster(veri) {
  const metin = JSON.stringify(veri);
  if (metin === sonVeri) return;
  sonVeri = metin;

  $('tv-standby-schedule-text').textContent = `Çalışma Saatleri: ${veri.calisma_saatleri}`;
  $('tv-offduty-schedule-text').textContent = `Hizmet Saatleri: ${veri.calisma_saatleri}`;
  ekranModunuAyarla(veri.ekran);
  if (veri.ekran === 'canli') {
    slaytlariOlustur(veri.hastalar);
  }
}

// Acil hastalar en üstte; sonra durum, vardiya (sabah, öğlen) ve isim sırası
function hastaSiralamasi(a, b) {
  if (a.acil !== b.acil) return a.acil ? -1 : 1;
  const durumFarki = DURUM_SIRASI.indexOf(a.durum) - DURUM_SIRASI.indexOf(b.durum);
  if (durumFarki) return durumFarki;
  const vardiyaSirasi = (v) => (v === 'SABAH' ? 1 : v === 'ÖGLEN' ? 2 : 3);
  const vardiyaFarki = vardiyaSirasi(a.vardiya) - vardiyaSirasi(b.vardiya);
  if (vardiyaFarki) return vardiyaFarki;
  return a.isim.localeCompare(b.isim, 'tr');
}

// =============================================================================
// SLAYTLAR
// =============================================================================
function slaytlariOlustur(hastalar) {
  const sirali = [...hastalar].sort(hastaSiralamasi);
  slaytlar = [];

  for (const tanim of SLAYT_GRUPLARI) {
    const gruptakiler = sirali.filter((h) => (DURUMLAR[h.durum] || DURUMLAR.BEKLEMEDE).slayt === tanim.grup);
    const sayfaSayisi = Math.max(1, Math.ceil(gruptakiler.length / SAYFA_BASINA_HASTA));
    for (let s = 0; s < sayfaSayisi; s++) {
      slaytlar.push({
        ...tanim,
        hastalar: gruptakiler.slice(s * SAYFA_BASINA_HASTA, (s + 1) * SAYFA_BASINA_HASTA),
        toplam: gruptakiler.length,
        sayfa: s + 1,
        sayfaSayisi,
      });
    }
  }

  const genislik = 100 / slaytlar.length;
  const serit = $('tv-carousel-track');
  serit.style.width = `${slaytlar.length * 100}%`;
  serit.innerHTML = slaytlar.map((s) => slaytHtml(s, genislik)).join('');

  $('tv-slide-dots').innerHTML = slaytlar
    .map((s, i) => `<div class="slide-dot" title="${s.baslik}" onclick="slaytaGit(${i})"></div>`)
    .join('');

  slaytaGit(aktifSlayt < slaytlar.length ? aktifSlayt : 0, false);
}

function slaytHtml(s, genislik) {
  const sayfaEki = s.sayfaSayisi > 1 ? ` (${s.sayfa}/${s.sayfaSayisi})` : '';
  const satirlar = s.hastalar.length
    ? s.hastalar.map(hastaSatiriHtml).join('')
    : '<div class="tv-empty-row">Bu aşamada hasta bulunmamaktadır.</div>';

  return `
    <div class="tv-slide" style="flex: 0 0 ${genislik}%; width: ${genislik}%; max-width: ${genislik}%;">
      <div class="slide-banner ${s.sinif}">
        <div class="slide-banner-info">
          <div class="banner-icon">
            <svg width="22" height="22" fill="none" stroke="currentColor" viewBox="0 0 24 24">${s.ikon}</svg>
          </div>
          <div class="banner-title-text"><h2>${s.baslik}${sayfaEki}</h2></div>
        </div>
        <div class="banner-count-badge">${s.toplam} Hasta</div>
      </div>
      <div class="tv-patient-grid" data-row-count="${s.hastalar.length}">${satirlar}</div>
    </div>`;
}

function hastaSatiriHtml(h) {
  const d = DURUMLAR[h.durum] || DURUMLAR.BEKLEMEDE;
  const not = d.not ? `<div class="masked-subtext"><span>${d.not}</span></div>` : '';
  const acilEtiketi = h.acil ? '🚨 ' : '';
  return `
    <div class="tv-patient-row ${d.satir || ''}">
      <div class="tv-patient-name-block">
        <div class="tv-patient-text-group">
          <div class="masked-name-text"><span class="patient-masked-name">${acilEtiketi}${h.isim}</span></div>
          ${not}
        </div>
      </div>
      <div class="tv-right-info">
        <div class="tv-status-badge ${d.rozet}"><span>●</span><span>${d.yazi}</span></div>
      </div>
    </div>`;
}

// Slayt süresi: boşsa 4 sn, doluysa hasta başına 5 sn (en fazla 25 sn)
function slaytSuresi(i) {
  const adet = slaytlar[i] ? slaytlar[i].hastalar.length : 0;
  return adet === 0 ? BOS_SLAYT_SN : Math.min(EN_UZUN_SLAYT_SN, adet * HASTA_BASINA_SN);
}

function slaytaGit(i, sureyiSifirla = true) {
  if (!slaytlar.length) return;
  aktifSlayt = (i + slaytlar.length) % slaytlar.length;
  $('tv-carousel-track').style.transform = `translateX(-${(100 / slaytlar.length) * aktifSlayt}%)`;
  document.querySelectorAll('#tv-slide-dots .slide-dot').forEach((nokta, j) => {
    nokta.classList.toggle('active', j === aktifSlayt);
  });
  if (sureyiSifirla || kalanSaniye <= 0) kalanSaniye = slaytSuresi(aktifSlayt);
  sayaciGoster();
}

function sayaciGoster() {
  $('timer-pill').textContent = `Sonraki Ekran: ${kalanSaniye}s`;
}

function slaytZamanlayicisi() {
  if (aktifMod !== 'canli') return;
  kalanSaniye--;
  if (kalanSaniye <= 0) slaytaGit(aktifSlayt + 1);
  else sayaciGoster();
}

// =============================================================================
// SAAT VE TAM EKRAN
// =============================================================================
function saatiGuncelle() {
  const simdi = new Date();
  $('live-time').textContent = simdi.toLocaleTimeString('tr-TR');
  $('live-date').textContent = simdi.toLocaleDateString('tr-TR', { weekday: 'short', month: 'long', day: 'numeric' });
}

function tamEkranDegistir() {
  if (document.fullscreenElement) document.exitFullscreen().catch(() => {});
  else document.documentElement.requestFullscreen().catch(() => {});
}

// Tarayıcı ilk tam ekran için bir tıklama isteyebilir: ilk tıklamada tam ekrana geç
function ilkTiklamadaTamEkran() {
  const gec = () => {
    if (!document.fullscreenElement) document.documentElement.requestFullscreen().catch(() => {});
  };
  setTimeout(gec, 300);
  window.addEventListener('click', gec, { once: true });
  window.addEventListener('keydown', gec, { once: true });
}

// =============================================================================
// BAŞLAT
// =============================================================================
document.addEventListener('DOMContentLoaded', () => {
  ekranModunuAyarla('bekleme');
  saatiGuncelle();
  setInterval(saatiGuncelle, 1000);
  setInterval(slaytZamanlayicisi, 1000);
  veriyiYenile();
  setInterval(veriyiYenile, YENILEME_MS);
  ilkTiklamadaTamEkran();
});
