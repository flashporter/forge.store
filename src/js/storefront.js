// FlashPorter Storefront UI: ready-to-deploy web catalog + FBI QR + 3DS preview bridge.
import { LANGUAGES, L, getLang, fmtSize, fmtDate } from './core/i18n.js';
import { qrSvg } from './ui/qr.js';

const UI = {
  tr: {
    storeTab: 'Mağaza',
    previewTab: '3DS Önizleme',
    eyebrow: 'ActionScript → C · Nintendo 3DS',
    heroTitle: 'Tüm <em>FlashPorter</em> oyunları. Tek yerde, 3DS\'in için.',
    heroSub:
      'Klasik Flash oyunları as2c ile satır satır yerel C koduna çevrilir ve doğrudan Nintendo 3DS donanımında çalışır. CIA veya 3DSX olarak indir, ya da FBI ile QR okutarak anında kur.',
    downloadStore: 'Mağazayı İndir (CIA)',
    launch3ds: '3DS Canlı Önizleme',
    pkgSub: 'Nintendo 3DS yerel mağaza uygulaması',
    statApps: 'Uygulama',
    statGames: 'Oyun',
    statDemos: 'Demo',
    statShots: 'Ekran Görüntüsü',
    searchPlaceholder: 'Oyun, yapımcı veya demo ara…',
    sortFeatured: 'Öne Çıkanlar',
    sortAz: 'A → Z',
    sortSize: 'Boyut (Küçükten)',
    sortYear: 'Yıl (En Yeni)',
    empty: 'Aramanla eşleşen oyun bulunamadı.',
    controlsAndHighlights: 'Öne Çıkanlar & Kontroller',
    screenshots: '3DS Çift Ekran Görüntüleri',
    fbiTitle: '3DS FBI QR Kurulumu',
    fbiHint: '3DS\'te FBI → Remote Install → Scan QR Code ile bu CIA dosyasını doğrudan kurabilirsin.',
    storeQrHint: 'Mağaza CIA dosyası yerelde builds/3ds/ altındadır; GitHub Release yayınlandığında QR doğrudan indirir.',
    dlCia: 'CIA İndir',
    dl3dsx: '3DSX İndir',
    viewGithub: 'GitHub Deposu ↗',
    inDev: 'Geliştiriliyor (henüz yayınlanmadı)',
    themeDark: 'Koyu',
    themeLight: 'Açık',
    timelineNote: '60 FPS · AS3 → as2c → ARM11 C',
    footerText: 'FlashPorter organizasyonu için yerel Nintendo 3DS mağazası · forge.store tabanlıdır ·',
    backToStore: '← Mağazaya Dön',
  },
  en: {
    storeTab: 'Store',
    previewTab: '3DS Preview',
    eyebrow: 'ActionScript → C · Nintendo 3DS',
    heroTitle: 'Every <em>FlashPorter</em> game. One place on your 3DS.',
    heroSub:
      'Classic Flash games translated line by line to native C with as2c and running directly on Nintendo 3DS hardware. Download CIA or 3DSX, or scan a QR code in FBI to install instantly.',
    downloadStore: 'Download Store (CIA)',
    launch3ds: 'Live 3DS Preview',
    pkgSub: 'Native Nintendo 3DS homebrew store',
    statApps: 'Apps',
    statGames: 'Games',
    statDemos: 'Demos',
    statShots: 'Screenshots',
    searchPlaceholder: 'Search games, authors or demos…',
    sortFeatured: 'Featured',
    sortAz: 'A → Z',
    sortSize: 'Size (Smallest)',
    sortYear: 'Year (Newest)',
    empty: 'No apps matched your search.',
    controlsAndHighlights: 'Highlights & Controls',
    screenshots: '3DS Dual-Screen Captures',
    fbiTitle: '3DS FBI QR Install',
    fbiHint: 'Open FBI → Remote Install → Scan QR Code on your 3DS to install this CIA directly.',
    storeQrHint: 'Local store CIA is packaged in builds/3ds/; once published as a GitHub Release, FBI installs it directly.',
    dlCia: 'Download CIA',
    dl3dsx: 'Download 3DSX',
    viewGithub: 'GitHub Repository ↗',
    inDev: 'In development (no release yet)',
    themeDark: 'Dark',
    themeLight: 'Light',
    timelineNote: '60 FPS · AS3 → as2c → ARM11 C',
    footerText: 'Native Nintendo 3DS store for the FlashPorter organization · built on forge.store ·',
    backToStore: '← Back to Store',
  },
};

function ui(key) {
  const l = getLang();
  return (UI[l] || UI.en)[key] ?? UI.en[key];
}

function esc(s) {
  return String(s ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

function ciaAsset(app) {
  return app?.releases?.stable?.assets?.cia || null;
}
function dsxAsset(app) {
  return app?.releases?.stable?.assets?.['3dsx'] || null;
}

export function initStorefront({ data, state, onModeChange }) {
  const root = document.getElementById('storefront');
  if (!root) return { render() {} };

  let activeCat = 'all';
  let query = '';
  let sortBy = 'featured';
  let openApp = null;
  let openShot = 0;
  let buildInfo = null;

  fetch('builds/3ds/update.json', { cache: 'no-cache' })
    .then((r) => (r.ok ? r.json() : null))
    .then((j) => {
      if (j) {
        buildInfo = j;
        render();
      }
    })
    .catch(() => {});

  function filteredApps() {
    const q = query.trim().toLowerCase();
    let list = data.apps.filter((a) => activeCat === 'all' || a.category === activeCat);
    if (q) {
      list = list.filter((a) => {
        const hay = `${a.title} ${a.author} ${a.id} ${L(a.tagline)}`.toLowerCase();
        return hay.includes(q);
      });
    }
    const copy = [...list];
    if (sortBy === 'az') copy.sort((a, b) => a.title.localeCompare(b.title));
    else if (sortBy === 'size') {
      copy.sort((a, b) => (ciaAsset(a)?.size || 9e12) - (ciaAsset(b)?.size || 9e12));
    } else if (sortBy === 'year') {
      copy.sort((a, b) => (b.origin?.year || 0) - (a.origin?.year || 0));
    }
    return copy;
  }

  function timelineHtml() {
    const ticks = [];
    for (let i = 1; i <= 38; i++) {
      const label = i === 1 || i % 5 === 0 ? i : '';
      const kf = i === 1 || i === 10 || i === 20 || i === 30 ? ' keyframe' : '';
      ticks.push(`<div class="fp-tick${kf}">${label}</div>`);
    }
    return `
      <div class="fp-timeline">
        <div class="fp-timeline-inner">
          <div class="fp-frames">${ticks.join('')}<div class="fp-playhead"></div></div>
          <div class="fp-fps-badge"><span class="fp-fps-dot"></span>${esc(ui('timelineNote'))}</div>
        </div>
      </div>`;
  }

  function modalHtml() {
    if (!openApp) return `<div class="fp-modal-backdrop" id="fp-modal-backdrop" hidden></div>`;
    const a = openApp;
    const cia = ciaAsset(a);
    const dsx = dsxAsset(a);
    const shots = a.shots || [];
    const active = shots[openShot] || shots[0] || null;
    const feats = L(a.features) || [];
    const meta = [a.author, a.origin?.year, a.origin?.platform ? `${a.origin.platform} → 3DS` : ''].filter(Boolean).join(' · ');
    const qrMarkup = cia?.url ? qrSvg(cia.url, { size: 176 }) : '';

    return `
      <div class="fp-modal-backdrop" id="fp-modal-backdrop">
        <div class="fp-modal" role="dialog" aria-modal="true" aria-label="${esc(a.title)}">
          <div class="fp-modal-banner" style="background-image:url('${esc(a.banner?.bg || '')}')">
            <div class="fp-modal-head">
              <img class="fp-modal-icon${a.pixelIcon ? ' pixel' : ''}" src="${esc(a.icon)}" alt="" />
              <div class="fp-modal-title">
                <h2>${esc(a.title)}</h2>
                <p>${esc(meta)}</p>
              </div>
              <button class="fp-modal-close" id="fp-close-modal" aria-label="Close">✕</button>
            </div>
          </div>
          <div class="fp-modal-grid">
            <div>
              <p style="margin:0 0 16px;color:var(--fp-ink-soft);line-height:1.55;font-size:14px">${esc(L(a.description))}</p>
              ${feats.length ? `
                <h3 class="fp-section-label">${esc(ui('controlsAndHighlights'))}</h3>
                <ul class="fp-highlights">${feats.map((f) => `<li>${esc(f)}</li>`).join('')}</ul>` : ''}
              ${shots.length ? `
                <h3 class="fp-section-label">${esc(ui('screenshots'))}</h3>
                <div class="fp-3ds-shots">
                  <div class="fp-3ds-screens">
                    <img class="top-shot" src="${esc(active.top)}" alt="Top screen" />
                    ${active.bottom ? `<img class="bot-shot" src="${esc(active.bottom)}" alt="Bottom screen" />` : ''}
                  </div>
                  ${shots.length > 1 ? `
                    <div class="fp-thumbs">
                      ${shots.map((s, i) => `
                        <button class="fp-thumb${i === openShot ? ' active' : ''}" data-shot="${i}">
                          <img src="${esc(s.top)}" alt="" />
                        </button>`).join('')}
                    </div>` : ''}
                </div>` : ''}
            </div>
            <div class="fp-qr-card">
              ${qrMarkup ? `
                <div class="fp-qr-title">${esc(ui('fbiTitle'))}</div>
                <div class="fp-qr-box">${qrMarkup}</div>
                <div class="fp-qr-hint">${esc(ui('fbiHint'))}</div>
              ` : `<div class="fp-qr-title">${esc(ui('inDev'))}</div>`}
              <div class="fp-dl-stack">
                ${cia ? `<a class="fp-btn primary" href="${esc(cia.url)}" target="_blank" rel="noopener">⬇ ${esc(ui('dlCia'))} · ${esc(fmtSize(cia.size))}</a>` : ''}
                ${dsx ? `<a class="fp-btn" href="${esc(dsx.url)}" target="_blank" rel="noopener">⬇ ${esc(ui('dl3dsx'))} · ${esc(fmtSize(dsx.size))}</a>` : ''}
                <a class="fp-btn" href="${esc(a.sourceUrl)}" target="_blank" rel="noopener">${esc(ui('viewGithub'))}</a>
              </div>
              ${cia?.sha256 ? `<div class="fp-hash-line">SHA-256: ${esc(cia.sha256)}</div>` : ''}
            </div>
          </div>
        </div>
      </div>`;
  }

  function render() {
    const apps = filteredApps();
    const gamesCount = data.apps.filter((a) => a.category === 'forge').length;
    const demosCount = data.apps.filter((a) => a.category === 'demos').length;
    const shotsCount = data.apps.reduce((s, a) => s + (a.shots?.length || 0), 0);
    const theme = state.get('theme');
    const ciaBytes = buildInfo?.files?.['forge-store.cia']?.bytes || 0;
    const dsxBytes = buildInfo?.files?.['forge-store.3dsx']?.bytes || 0;
    const ver = buildInfo?.version || '1.8';

    const backBtn = document.getElementById('fp-back-store');
    if (backBtn) backBtn.textContent = ui('backToStore');

    root.innerHTML = `
      <header class="fp-nav">
        <div class="fp-nav-inner">
          <a class="fp-brand" href="#top">
            <img class="fp-emblem" src="assets/brand/forge-icon.png" alt="FlashPorter" />
            <div class="fp-wordmark"><b>flashporter.</b><span>store</span></div>
          </a>
          <div class="fp-nav-pill" role="tablist">
            <button class="active" data-switch-mode="store">${esc(ui('storeTab'))}</button>
            <button data-switch-mode="console">🎮 ${esc(ui('previewTab'))}</button>
          </div>
          <div class="fp-nav-controls">
            <select class="fp-select" id="fp-lang" aria-label="Language">
              ${LANGUAGES.map((l) => `<option value="${l.id}"${l.id === getLang() ? ' selected' : ''}>${esc(l.name)}</option>`).join('')}
            </select>
            <button class="fp-icon-btn" id="fp-theme-toggle">
              ${theme === 'dark' ? '☀ ' + esc(ui('themeLight')) : '🌙 ' + esc(ui('themeDark'))}
            </button>
            <a class="fp-icon-btn" href="https://github.com/flashporter" target="_blank" rel="noopener">GitHub ↗</a>
          </div>
        </div>
      </header>
      ${timelineHtml()}
      <main class="fp-main" id="top">
        <section class="fp-hero">
          <div class="fp-hero-copy">
            <div class="fp-eyebrow">⚡ ${esc(ui('eyebrow'))}</div>
            <h1>${ui('heroTitle')}</h1>
            <p>${esc(ui('heroSub'))}</p>
            <div class="fp-cta-row">
              <a class="fp-btn primary" href="builds/3ds/forge-store.cia" download="flashporter-store-v${esc(ver)}.cia">
                ⬇ ${esc(ui('downloadStore'))}${ciaBytes ? ' · ' + esc(fmtSize(ciaBytes)) : ''}
              </a>
              <button class="fp-btn" data-switch-mode="console">🎮 ${esc(ui('launch3ds'))}</button>
            </div>
            <div class="fp-stats">
              <span><strong>${data.apps.length}</strong> ${esc(ui('statApps'))}</span>
              <span><strong>${gamesCount}</strong> ${esc(ui('statGames'))}</span>
              <span><strong>${demosCount}</strong> ${esc(ui('statDemos'))}</span>
              <span><strong>${shotsCount}</strong> ${esc(ui('statShots'))}</span>
              <span><strong>v${esc(ver)}</strong> · ${esc(fmtDate(data.store.updated))}</span>
            </div>
          </div>
          <aside class="fp-hero-card">
            <div class="fp-pkg-head">
              <img class="fp-pkg-icon" src="3ds/meta/icon.png" alt="flashporter.store icon" />
              <div class="fp-pkg-meta">
                <h2>flashporter.store v${esc(ver)}</h2>
                <small>${esc(ui('pkgSub'))}</small>
              </div>
            </div>
            <div class="fp-pkg-links">
              <a class="fp-btn primary" href="builds/3ds/forge-store.cia" download="flashporter-store-v${esc(ver)}.cia">
                CIA${ciaBytes ? ' · ' + esc(fmtSize(ciaBytes)) : ''}
              </a>
              <a class="fp-btn" href="builds/3ds/forge-store.3dsx" download="flashporter-store-v${esc(ver)}.3dsx">
                3DSX${dsxBytes ? ' · ' + esc(fmtSize(dsxBytes)) : ''}
              </a>
            </div>
            <div class="fp-pkg-note">
              <span>Title ID: <code>000400000F0F5F00</code></span>
              <a href="builds/3ds/SHA256SUMS" target="_blank" style="color:var(--forge);font-weight:700;text-decoration:none">SHA256SUMS ↗</a>
            </div>
          </aside>
        </section>

        <section class="fp-toolbar">
          <div class="fp-tabs">
            ${data.categories.map((cat) => {
              const count = cat.id === 'all' ? data.apps.length : data.apps.filter((a) => a.category === cat.id).length;
              return `<button class="fp-tab${activeCat === cat.id ? ' active' : ''}" data-cat="${esc(cat.id)}">
                ${esc(L(cat.label))} <span class="cnt">${count}</span>
              </button>`;
            }).join('')}
          </div>
          <div class="fp-search-wrap">
            <input class="fp-search" id="fp-search" type="search" value="${esc(query)}" placeholder="${esc(ui('searchPlaceholder'))}" />
            <select class="fp-select" id="fp-sort" aria-label="Sort">
              <option value="featured"${sortBy === 'featured' ? ' selected' : ''}>${esc(ui('sortFeatured'))}</option>
              <option value="az"${sortBy === 'az' ? ' selected' : ''}>${esc(ui('sortAz'))}</option>
              <option value="size"${sortBy === 'size' ? ' selected' : ''}>${esc(ui('sortSize'))}</option>
              <option value="year"${sortBy === 'year' ? ' selected' : ''}>${esc(ui('sortYear'))}</option>
            </select>
          </div>
        </section>

        <section class="fp-grid">
          ${apps.length ? apps.map((app) => {
            const cia = ciaAsset(app);
            const catObj = data.categories.find((c) => c.id === app.category);
            const catLabel = catObj ? L(catObj.label) : app.category;
            const sub = [app.author, app.origin?.year].filter(Boolean).join(' · ');
            return `
              <button class="fp-card" data-app="${esc(app.id)}" style="--card-accent:${esc(app.color || '#e62429')}">
                <div class="fp-card-banner" style="background-image:url('${esc(app.banner?.bg || '')}')">
                  <span class="fp-card-badge">${esc(catLabel)}</span>
                  ${cia ? `<span class="fp-card-size">${esc(fmtSize(cia.size))}</span>` : ''}
                </div>
                <div class="fp-card-body">
                  <div class="fp-card-top">
                    <img class="fp-card-icon${app.pixelIcon ? ' pixel' : ''}" src="${esc(app.icon)}" alt="" loading="lazy" />
                    <div class="fp-card-title-wrap">
                      <h3 class="fp-card-title">${esc(app.title)}</h3>
                      <div class="fp-card-sub">${esc(sub)}</div>
                    </div>
                  </div>
                  <p class="fp-card-desc">${esc(L(app.tagline))}</p>
                  <div class="fp-card-foot">
                    <div class="fp-chip-row">
                      ${cia ? '<span class="fp-mini-chip mint">CIA</span>' : ''}
                      ${dsxAsset(app) ? '<span class="fp-mini-chip">3DSX</span>' : ''}
                      ${(app.shots?.length || 0) > 0 ? `<span class="fp-mini-chip">📷 ${app.shots.length}</span>` : ''}
                    </div>
                    <span>${app.releases?.stable?.tag ? esc(app.releases.stable.tag) : 'dev'}</span>
                  </div>
                </div>
              </button>`;
          }).join('') : `<div class="fp-empty">${esc(ui('empty'))}</div>`}
        </section>
      </main>
      <footer class="fp-footer">
        ${esc(ui('footerText'))}
        <a href="https://github.com/flashporter" target="_blank" rel="noopener">github.com/flashporter</a>
      </footer>
      ${modalHtml()}
    `;

    // Wire interactions
    root.querySelectorAll('[data-switch-mode]').forEach((btn) => {
      btn.addEventListener('click', () => onModeChange(btn.dataset.switchMode));
    });
    const langSel = root.querySelector('#fp-lang');
    langSel?.addEventListener('change', () => state.set('lang', langSel.value));
    root.querySelector('#fp-theme-toggle')?.addEventListener('click', () => {
      state.set('theme', state.get('theme') === 'dark' ? 'light' : 'dark');
    });
    root.querySelectorAll('[data-cat]').forEach((btn) => {
      btn.addEventListener('click', () => {
        activeCat = btn.dataset.cat;
        render();
      });
    });
    const searchInput = root.querySelector('#fp-search');
    searchInput?.addEventListener('input', (e) => {
      query = e.target.value;
      const pos = e.target.selectionStart;
      render();
      const again = root.querySelector('#fp-search');
      if (again) {
        again.focus();
        again.setSelectionRange(pos, pos);
      }
    });
    const sortSel = root.querySelector('#fp-sort');
    sortSel?.addEventListener('change', () => {
      sortBy = sortSel.value;
      render();
    });
    root.querySelectorAll('[data-app]').forEach((card) => {
      card.addEventListener('click', () => {
        openApp = data.apps.find((a) => a.id === card.dataset.app) || null;
        openShot = 0;
        render();
      });
    });
    root.querySelector('#fp-close-modal')?.addEventListener('click', () => {
      openApp = null;
      render();
    });
    root.querySelector('#fp-modal-backdrop')?.addEventListener('click', (e) => {
      if (e.target.id === 'fp-modal-backdrop') {
        openApp = null;
        render();
      }
    });
    root.querySelectorAll('[data-shot]').forEach((t) => {
      t.addEventListener('click', () => {
        openShot = Number(t.dataset.shot);
        render();
      });
    });
  }

  addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && openApp) {
      openApp = null;
      render();
    }
  });

  render();
  return { render };
}
