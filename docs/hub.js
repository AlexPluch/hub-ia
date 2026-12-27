// Tri, filtres et dépliage. Sans JavaScript, toutes les données restent visibles.
"use strict";
document.documentElement.classList.add("js");

// Tri d'une colonne ; une valeur inconnue va toujours à la fin.
document.querySelectorAll(".classement thead button").forEach((bouton) => {
  bouton.addEventListener("click", () => {
    const entete = bouton.closest("th");
    const colonne = entete.cellIndex;
    const sens = entete.getAttribute("aria-sort") === "ascending" ? -1 : 1;
    entete.parentElement.querySelectorAll("th").forEach((th) => th.removeAttribute("aria-sort"));
    entete.setAttribute("aria-sort", sens === 1 ? "ascending" : "descending");
    const corps = entete.closest("table").tBodies[0];
    const valeur = (ligne) => ligne.cells[colonne].dataset.tri;
    [...corps.rows]
      .sort((a, b) => {
        const x = valeur(a), y = valeur(b);
        if (x === "" || y === "") return (x === "") - (y === "");
        return sens * (x - y) || a.cells[0].dataset.tri - b.cells[0].dataset.tri;
      })
      .forEach((ligne) => corps.append(ligne));
    entete.closest(".classement").dispatchEvent(new Event("reordonne"));
  });
});

// Graphiques : une bulle décrit le point le plus proche du pointeur (24 px au plus).
document.querySelectorAll(".plan").forEach((plan) => {
  const points = [...plan.querySelectorAll("b")];
  const bulle = document.createElement("div");
  bulle.className = "bulle";
  bulle.hidden = true;
  plan.append(bulle);
  let vise = null;
  const viser = (point) => {
    if (point === vise) return;
    if (vise) vise.classList.remove("vise");
    vise = point;
    bulle.hidden = !point;
    if (!point) return;
    point.classList.add("vise");
    const [nom, detail] = point.dataset.info.split("|");
    const titre = document.createElement("strong");
    titre.textContent = nom;
    bulle.replaceChildren(titre, detail);
    const x = point.offsetLeft, y = point.offsetTop;
    bulle.style.left = `${Math.max(0, Math.min(x - bulle.offsetWidth / 2, plan.clientWidth - bulle.offsetWidth))}px`;
    bulle.style.top = `${y > bulle.offsetHeight + 12 ? y - bulle.offsetHeight - 10 : y + 32}px`;
  };
  const chercher = (e) => {
    let proche = null, ecart = 24;
    points.forEach((p) => {
      const r = p.getBoundingClientRect();
      const d = Math.hypot(e.clientX - r.x - r.width / 2, e.clientY - r.y - r.height / 2);
      if (d < ecart) { ecart = d; proche = p; }
    });
    viser(proche);
  };
  plan.addEventListener("pointermove", chercher);
  plan.addEventListener("pointerdown", chercher);
  plan.addEventListener("pointerleave", () => viser(null));
});

// Robots : les yeux suivent le pointeur, un clic les fait sauter. Rien ne bouge si le système demande moins d'animations.
const calme = matchMedia("(prefers-reduced-motion: reduce)").matches;
const sauter = (robot) => {
  if (!robot || calme) return;
  robot.classList.remove("saute");
  void robot.getBoundingClientRect(); // relance l'animation si elle était en cours
  robot.classList.add("saute");
};
const robots = [...document.querySelectorAll(".robot")];
robots.forEach((robot) => {
  robot.addEventListener("click", () => sauter(robot));
  robot.addEventListener("animationend", (e) => { if (e.animationName === "saute") robot.classList.remove("saute"); });
});
if (robots.length && !calme) {
  let prevu = false;
  addEventListener("pointermove", (e) => {
    if (prevu) return;
    prevu = true;
    requestAnimationFrame(() => {
      prevu = false;
      const places = robots.map((r) => r.getBoundingClientRect()); // lire d'abord, écrire ensuite
      robots.forEach((robot, i) => {
        const p = places[i];
        if (!p.width || p.bottom < 0 || p.top > innerHeight) return;
        const x = e.clientX - p.x - p.width / 2, y = e.clientY - p.y - p.height * .33;
        const angle = Math.atan2(y, x), force = Math.min(1, Math.hypot(x, y) / 260);
        robot.style.setProperty("--dx", (34 * force * Math.cos(angle)).toFixed(1));
        robot.style.setProperty("--dy", (26 * force * Math.sin(angle)).toFixed(1));
      });
    });
  }, { passive: true });
}

// « Trouver mon IA » : les réponses sont déjà dans la page, on montre celle qui correspond aux trois choix.
const guide = document.querySelector(".guide");
if (guide) {
  guide.hidden = false;
  const form = guide.querySelector("form");
  const repondre = () => {
    const visuel = "visuel" in form.querySelector("[name=usage]:checked").dataset; // pas de prix connus : pas de question de budget
    form.querySelector(".budget").hidden = visuel;
    const choix = `${form.usage.value} ${visuel ? "meilleur" : form.budget.value} ${form.contrainte.value}`;
    guide.querySelectorAll(".conseil").forEach((c) => { c.hidden = c.dataset.choix !== choix; });
  };
  form.addEventListener("change", () => { repondre(); sauter(guide.querySelector(".robot")); });
  form.addEventListener("submit", (e) => e.preventDefault());
  repondre();
}

// Accueil : changer d'usage sans quitter la page.
document.querySelectorAll(".sommaire a[data-vue]").forEach((lien) => {
  lien.addEventListener("click", (e) => {
    if (e.ctrlKey || e.metaKey || e.shiftKey) return;
    e.preventDefault();
    const section = lien.closest(".graphique");
    section.querySelectorAll("a[data-vue]").forEach((a) => a.toggleAttribute("aria-current", a === lien));
    lien.setAttribute("aria-current", "true");
    section.querySelectorAll(".vue").forEach((v) => { v.hidden = v.dataset.vue !== lien.dataset.vue; });
    sauter(section.querySelector(".vue:not([hidden]) .m1 .robot"));
  });
});

const VISIBLES = 10;
document.querySelectorAll(".classement").forEach((section) => {
  const bouton = section.querySelector(".plus");
  if (!bouton) return;
  bouton.hidden = false;
  bouton.addEventListener("click", () => {
    section.classList.add("ouvert");
    bouton.hidden = true;
  });
  // Après un tri, ce sont les 10 premières lignes du nouvel ordre qui restent visibles.
  section.addEventListener("reordonne", () => {
    [...section.querySelectorAll("tbody tr")].forEach((l, i) => l.classList.toggle("suite", i >= VISIBLES));
  });
});

const filtreModeles = document.querySelector("#filtre-modeles");
if (filtreModeles) {
  filtreModeles.hidden = false;
  const appliquer = () => {
    const mots = filtreModeles.nom.value.toLowerCase().split(/\s+/).filter(Boolean);
    const actif = mots.length > 0 || filtreModeles.ouvert.checked;
    let total = 0;
    document.querySelectorAll(".classement").forEach((section) => {
      let trouves = 0;
      section.querySelectorAll("tbody tr").forEach((ligne) => {
        const garde = mots.every((m) => ligne.dataset.nom.includes(m))
          && (!filtreModeles.ouvert.checked || "ouvert" in ligne.dataset);
        ligne.hidden = !garde;
        trouves += garde;
      });
      const bouton = section.querySelector(".plus");
      section.classList.toggle("ouvert", actif || Boolean(bouton && bouton.dataset.clique));
      if (bouton) bouton.hidden = actif || Boolean(bouton.dataset.clique);
      section.hidden = trouves === 0;
      const nuage = section.querySelector(".nuage");
      if (nuage) nuage.hidden = actif; // le graphique ne suit pas la recherche : on montre les lignes trouvées
      total += trouves;
    });
    filtreModeles.querySelector("output").textContent = !actif ? ""
      : total ? `${total} résultat${total > 1 ? "s" : ""}` : "Aucun modèle trouvé dans ces classements.";
  };
  document.querySelectorAll(".plus").forEach((b) => b.addEventListener("click", () => { b.dataset.clique = "1"; }));
  filtreModeles.addEventListener("input", appliquer);
  filtreModeles.addEventListener("submit", (e) => e.preventDefault());
  appliquer();
}

const filtreFrise = document.querySelector("#filtre-frise");
if (filtreFrise) {
  filtreFrise.hidden = false;
  const appliquer = () => {
    const types = new Set([...filtreFrise.querySelectorAll("[name=type]:checked")].map((c) => c.value));
    const editeur = filtreFrise.editeur.value;
    const nombres = {};
    let total = 0;
    document.querySelectorAll(".mois").forEach((mois) => {
      let trouves = 0;
      mois.querySelectorAll("li").forEach((li) => {
        const possible = (filtreFrise.mineure.checked || !("mineure" in li.dataset))
          && (!editeur || li.dataset.editeur === editeur);
        const garde = possible && types.has(li.dataset.type);
        nombres[li.dataset.type] = (nombres[li.dataset.type] || 0) + possible;
        li.hidden = !garde;
        trouves += garde;
      });
      mois.hidden = trouves === 0;
      total += trouves;
    });
    // Le nombre d'un filtre = ce que sa case ajoute à la liste, avec les autres réglages choisis.
    filtreFrise.querySelectorAll("[name=type]").forEach((c) => {
      c.parentElement.querySelector(".nombre").textContent = nombres[c.value] || 0;
    });
    filtreFrise.querySelector("output").textContent = total ? `${total} affichées` : "Rien avec ces filtres.";
  };
  filtreFrise.addEventListener("input", appliquer);
  appliquer();
}

const filtreBiblio = document.querySelector("#filtre-biblio");
if (filtreBiblio) {
  filtreBiblio.hidden = false;
  // Recherche sans tenir compte des accents ni des majuscules.
  const simple = (t) => t.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase();
  const fiches = [...document.querySelectorAll(".rubrique .frise > li")].map((li) => ({ li, texte: simple(li.dataset.nom) }));
  const appliquer = () => {
    const mots = simple(filtreBiblio.nom.value).split(/\s+/).filter(Boolean);
    const statuts = new Set([...filtreBiblio.querySelectorAll("[name=statut]:checked")].map((c) => c.value));
    const rubrique = filtreBiblio.rubrique.value;
    let total = 0;
    fiches.forEach(({ li, texte }) => {
      const garde = statuts.has(li.dataset.statut) && mots.every((m) => texte.includes(m))
        && (!rubrique || li.closest(".rubrique").id === rubrique);
      li.hidden = !garde;
      total += garde;
    });
    document.querySelectorAll(".rubrique").forEach((s) => { s.hidden = !s.querySelector(".frise > li:not([hidden])"); });
    filtreBiblio.querySelector("output").textContent = total
      ? `${total} résultat${total > 1 ? "s" : ""}` : "Rien avec ces filtres.";
  };
  filtreBiblio.addEventListener("input", appliquer);
  filtreBiblio.addEventListener("submit", (e) => e.preventDefault());
  appliquer();
}
