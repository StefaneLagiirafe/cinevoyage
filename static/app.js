// CinéVoyage : carte, catalogue filtrable et fiches. Données dans window.CV (injectées par build.py).
{
  const CV = window.CV;
  const DATA = CV.oeuvres;
  const $ = s => document.querySelector(s);
  const esc = v => String(v ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const pluriel = (n, s, p) => `${n} ${n > 1 ? p : s}`;
  // Vignette Wikimedia Commons avec son crédit obligatoire (auteur et licence, chacun lié à sa source).
  const photo = l => !l.photo ? '' : `<figure class="photo"><img src="${esc(l.photo.miniature)}" alt="${esc(l.nom)}" loading="lazy"><figcaption>Photo <a href="${esc(l.photo.page)}" target="_blank" rel="noopener">${esc(l.photo.auteur)}</a>, ${l.photo.licence_url ? `<a href="${esc(l.photo.licence_url)}" target="_blank" rel="noopener">${esc(l.photo.licence)}</a>` : esc(l.photo.licence)}</figcaption></figure>`;
  // « Dans : Saison 1, épisode 1 · … et 4 autres » : les trois premiers, le reste à déplier.
  const apparitions = liste => {
    if (!liste || !liste.length) return '';
    const debut = liste.slice(0, 3).map(esc).join(' · '), reste = liste.slice(3);
    return `<div class="apps"><span class="dans">Dans :</span> ${debut}${reste.length ? ` <details><summary>et ${pluriel(reste.length, 'autre', 'autres')}</summary>${reste.map(esc).join(' · ')}</details>` : ''}</div>`;
  };

  // ---------- Carte ----------
  const carte = L.map('carte', {zoomControl: true, worldCopyJump: true, minZoom: 2, scrollWheelZoom: false})
    .setView([30, 10], 2);
  carte.on('focus', () => carte.scrollWheelZoom.enable());
  carte.on('blur', () => carte.scrollWheelZoom.disable());
  carte.attributionControl.setPrefix('');
  if (CV.tuiles) {
    L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
      maxZoom: 18, attribution: '© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
    }).addTo(carte);
  } else {
    fetch(CV.racine + 'assets/land.json').then(r => r.json()).then(g => {
      L.geoJSON(g, {style: {className: 'land', weight: .6, fillOpacity: 1}, interactive: false}).addTo(carte).bringToBack();
    }).catch(() => {});
  }

  const epingles = [];  // {oeuvre, lieu, marker}
  for (const o of DATA) {
    o.lieux.forEach((l, i) => {
      const m = L.circleMarker([l.lat, l.lon], {radius: 7, className: 'pin', weight: 2, fillOpacity: 1});
      m.bindPopup(`<div class="pop"><b>${esc(l.nom)}</b><small>${esc([l.ville, l.pays].filter(Boolean).join(', '))}</small><br>${esc(o.titre)} · ${esc(l.scene)}<br><a href="#${esc(o.slug)}">Voir la fiche</a></div>`);
      m.addTo(carte);
      epingles.push({o, l, i, m});
    });
  }
  const cadrer = liste => {
    if (!liste.length) return;
    const b = L.latLngBounds(liste.map(e => [e.l.lat, e.l.lon]));
    carte.flyToBounds(b, {padding: [40, 40], maxZoom: 13, duration: matchMedia('(prefers-reduced-motion: reduce)').matches ? 0 : .8});
  };
  const surligner = slug => epingles.forEach(e => {
    const el = e.m.getElement();
    if (el) el.classList.toggle('dim', !!slug && e.o.slug !== slug);
  });

  // ---------- Page statique d'une œuvre ----------
  if (CV.mode === 'page') {
    const mes = epingles.filter(e => e.o.slug === CV.slug);
    surligner(CV.slug);
    setTimeout(() => cadrer(mes), 50);
    document.addEventListener('click', ev => {
      const b = ev.target.closest('[data-voir]');
      if (!b) return;
      const e = mes[+b.dataset.voir];
      carte.flyTo([e.l.lat, e.l.lon], 15); e.m.openPopup();
      $('#carte').scrollIntoView({behavior: 'smooth'});
    });
  } else {
    // ---------- Catalogue ----------
    let filtre = 'tout', texte = '';
    const norm = s => s.normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase();
    const billet = o => `
      <a class="ticket" href="#${esc(o.slug)}">
        ${o.illustration ? `<img class="vignette" src="${CV.racine}assets/illustrations/${esc(o.slug)}.svg" alt="" loading="lazy">` : ''}
        <div class="main">
          <h3>${esc(o.titre)}</h3>
          <p>${esc(o.pitch)}</p>
          <div class="villes">${esc(o.villes.slice(0, 4).join(' · '))}${o.villes.length > 4 ? ' …' : ''}</div>
        </div>
        <div class="stub"><span>${esc(o.type_libelle)}</span><b>${o.lieux.length}</b><span>${o.lieux.length > 1 ? 'lieux' : 'lieu'}</span><em>Partir →</em></div>
      </a>`;
    const rendreCatalogue = () => {
      const q = norm(texte.trim());
      const liste = DATA.filter(o => (filtre === 'tout' || o.type === filtre) &&
        (!q || norm([o.titre, o.titre_original, ...o.villes, ...o.pays].join(' ')).includes(q)));
      $('#tickets').innerHTML = liste.length ? liste.map(billet).join('')
        : '<p class="vide">Aucune œuvre ne correspond. Essayez un titre, une ville ou un pays.</p>';
      $('#compte').textContent = pluriel(liste.length, 'œuvre', 'œuvres');
    };
    document.querySelectorAll('.chip').forEach(c => c.addEventListener('click', () => {
      filtre = c.dataset.type;
      document.querySelectorAll('.chip').forEach(x => x.setAttribute('aria-pressed', x === c));
      rendreCatalogue();
    }));
    $('#q').addEventListener('input', ev => { texte = ev.target.value; rendreCatalogue(); });

    // ---------- Fiche ----------
    const rendreFiche = o => {
      const offres = o.offres.map(f => `
        <a class="offre" href="${esc(f.url)}" rel="sponsored noopener" target="_blank">
          <b>${esc(f.titre)}</b><span>${esc(f.fournisseur)}${f.prix_des ? ` · dès ${esc(f.prix_des)} €` : ''}</span></a>`).join('');
      const recherches = o.recherches.map((r, i) => `
        <a class="btn ${i ? 'alt' : ''}" href="${esc(r.url)}" rel="sponsored noopener" target="_blank">Visites ${esc(o.titre)} sur ${esc(r.fournisseur)}</a>`).join('');
      $('#fiche-contenu').innerHTML = `
        ${o.illustration ? `<img class="affiche" src="${CV.racine}assets/illustrations/${esc(o.slug)}.svg" alt="Illustration : ${esc(o.titre)}">` : ''}
        <div class="pass">
          <div><small>À l'écran · ${esc(o.type_libelle)} · ${esc(o.annees)}</small><h2>${esc(o.titre)}</h2>
            ${o.titre_original !== o.titre ? `<div class="orig">${esc(o.titre_original)}</div>` : ''}</div>
          <div class="fleche" aria-hidden="true">→</div>
          <div><small>Destinations</small><div class="dest">${esc(o.pays.join(' · '))}</div>
            <small>${pluriel(o.lieux.length, 'lieu', 'lieux')} · ${esc(o.villes.join(', '))}</small></div>
        </div>
        <p class="pitch">${esc(o.pitch)}</p>
        <div class="cols">
          <section><h3>Les lieux</h3><ol class="lieux">${o.lieux.map((l, i) => `
            <li${l.photo ? ' class="avec-photo"' : ''}><div class="nom">${esc(l.nom)}${l.acces_libelle ? `<span class="badge">${esc(l.acces_libelle)}</span>` : ''}</div>
              <div class="meta">${esc([l.ville, l.pays].filter(Boolean).join(', ') || 'Wikidata')} · ${esc(l.scene)}</div>
              ${apparitions(l.apparitions)}
              <div class="act"><button type="button" data-voir="${i}">Voir sur la carte</button>
                <a href="${esc(l.osm)}" target="_blank" rel="noopener">Ouvrir dans OpenStreetMap</a></div>
              ${photo(l)}</li>`).join('')}
          </ol></section>
          <aside class="aller"><h3>Y aller</h3>
            ${offres || '<p class="petit" style="margin-top:0">Aucune offre sélectionnée pour l’instant.</p>'}
            ${recherches}
            <p class="petit">Liens partenaires : le site peut toucher une commission, sans surcoût pour vous.</p>
          </aside>
        </div>`;
      $('#fiche-contenu').querySelectorAll('[data-voir]').forEach(b => b.addEventListener('click', () => {
        const e = epingles.find(x => x.o === o && x.i === +b.dataset.voir);
        carte.flyTo([e.l.lat, e.l.lon], 15); e.m.openPopup();
        $('#carte').scrollIntoView({behavior: 'smooth'});
      }));
    };

    const router = () => {
      const slug = decodeURIComponent(location.hash.slice(1));
      const o = DATA.find(x => x.slug === slug);
      $('#catalogue').hidden = !!o;
      $('#fiche').hidden = !o;
      carte.closePopup();
      if (o) {
        rendreFiche(o);
        document.title = `${o.titre} : lieux et voyages · ${CV.nom}`;
        surligner(o.slug);
        cadrer(epingles.filter(e => e.o === o));
        window.scrollTo({top: 0});
      } else {
        document.title = `${CV.nom} · lieux de films, séries et romans`;
        surligner(null);
        cadrer(epingles);
      }
    };
    window.addEventListener('hashchange', router);
    rendreCatalogue();
    router();
  }
}
