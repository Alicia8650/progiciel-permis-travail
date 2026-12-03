"""
Version web de démonstration du progiciel de permis de travail.

Application Streamlit de démonstration publique : elle réutilise le
moteur du logiciel de bureau (analyse préliminaire des risques et
contrôle systématique des incompatibilités avant autorisation) sur un
jeu de données entièrement fictif.

Aucune donnée réelle, aucun nom d'entreprise réelle.
"""

from datetime import date

import pandas as pd
import streamlit as st

from service import SCENARIO_GUIDE, ServicePermis

st.set_page_config(
    page_title="Permis de travail — Démonstration",
    page_icon="🦺",
    layout="wide",
)


@st.cache_resource
def moteur():
    """Moteur de démonstration, chargé une seule fois."""
    return ServicePermis()


svc = moteur()

if "registre_session" not in st.session_state:
    st.session_state.registre_session = []
if "dernier_resultat" not in st.session_state:
    st.session_state.dernier_resultat = None
if "dernier_permis" not in st.session_state:
    st.session_state.dernier_permis = None
if "dernier_pdf" not in st.session_state:
    st.session_state.dernier_pdf = None

ZONES = svc.lister_zones()
ACTIVITES = svc.lister_activites()
ZONE_PAR_NOM = {z["nom"]: z["id"] for z in ZONES}
NOMS_ZONES = [z["nom"] for z in ZONES]
NOMS_ACTIVITES = [a["nom"] for a in ACTIVITES]

DATE_DEMO = date(2026, 11, 24)


# ----------------------------------------------------------------------
# Affichage d'un résultat d'évaluation
# ----------------------------------------------------------------------
def afficher_resultat(resultat, permis=None, pdf=None):
    if resultat["autorisation_accordee"]:
        st.success(
            f"✅ **Autorisation accordée** — {resultat['activite']} dans "
            f"« {resultat['zone']} », du {resultat['date_debut']} "
            f"au {resultat['date_fin']}.")
        if permis is not None:
            st.info(
                f"Permis **{permis['id']}** enregistré dans le registre de "
                "cette session : il occupe désormais sa zone pour vos "
                "prochaines demandes de la session.")
            if pdf:
                st.download_button(
                    "📄 Télécharger le permis en PDF",
                    data=pdf,
                    file_name=f"permis_{permis['id']}.pdf",
                    mime="application/pdf",
                )
    else:
        st.error(
            f"⛔ **Autorisation refusée** — {resultat['activite']} dans "
            f"« {resultat['zone']} », du {resultat['date_debut']} "
            f"au {resultat['date_fin']}.")

    col1, col2, col3 = st.columns(3)
    col1.metric("Niveau de risque APR", resultat["niveau_risque"] or "—")
    col2.metric("Score de risque", resultat["score_risque"])
    col3.metric("Niveau de conflit", resultat["niveau_conflit"])

    if resultat["motifs"]:
        st.markdown("**Motifs de la décision :**")
        for motif in resultat["motifs"]:
            st.markdown(f"- {motif}")

    if resultat["conflits"]:
        st.markdown("**Conflits détectés :**")
        st.dataframe(
            pd.DataFrame([{
                "Permis en place": c["permis_id"],
                "Activité en conflit": c["activite_conflictuelle"],
                "Période": c["periode_existante"],
                "Sévérité": c["severite"],
            } for c in resultat["conflits"]]),
            hide_index=True, use_container_width=True)

    if resultat["incompatibilites_theoriques"]:
        st.markdown(
            "**Incompatibilités théoriques de cette activité dans cette "
            "zone :** " + ", ".join(resultat["incompatibilites_theoriques"]))

    with st.expander("Recommandations et mesures de sécurité"):
        if resultat["recommandations"]:
            st.markdown("**Recommandations :**")
            for reco in resultat["recommandations"]:
                st.markdown(f"- {reco}")
        if resultat["mesures_securite"]:
            st.markdown("**Mesures de sécurité :**")
            for mesure in resultat["mesures_securite"]:
                st.markdown(f"- {mesure}")


def lancer_scenario_guide():
    """Évalue le scénario guidé et affiche aussitôt le résultat."""
    resultat = svc.evaluer_demande(
        SCENARIO_GUIDE["zone_id"], SCENARIO_GUIDE["activite"],
        SCENARIO_GUIDE["date_debut"], SCENARIO_GUIDE["date_fin"],
        demandeur=SCENARIO_GUIDE["demandeur"],
        description=SCENARIO_GUIDE["description"],
        registre_session=st.session_state.registre_session)
    st.session_state.dernier_resultat = resultat
    st.session_state.dernier_permis = None
    st.session_state.dernier_pdf = None
    return resultat


# ----------------------------------------------------------------------
# Navigation
# ----------------------------------------------------------------------
page = st.sidebar.radio(
    "Navigation",
    ["Accueil", "Demande de permis", "Tableau de bord"],
    key="page",
)
st.sidebar.markdown("---")
st.sidebar.markdown(
    "**Registre de votre session** : "
    f"{len(st.session_state.registre_session)} permis accordé(s)")
st.sidebar.caption(
    "Démonstration sur données entièrement fictives. "
    "Aucune donnée réelle n'est utilisée.")


# ----------------------------------------------------------------------
# Page Accueil
# ----------------------------------------------------------------------
if page == "Accueil":
    st.title("🦺 Permis de travail : le contrôle avant l'autorisation")
    st.markdown(
        """
Dans beaucoup d'usines, le permis de travail reste un formulaire
papier. Il repose sur une chaîne de vigilance humaine, et il suffit
d'un oubli pour que deux travaux incompatibles démarrent en même
temps dans la même zone : un travail à chaud pendant un nettoyage,
par exemple, est un scénario classique d'accident d'intervention.

Cet outil démontre le principe inverse : **chaque demande est
contrôlée systématiquement avant autorisation**.

1. **Évaluation des risques** : la demande est cotée à partir d'une
   analyse préliminaire des risques (APR) menée zone par zone.
2. **Contrôle des incompatibilités** : l'activité demandée est
   croisée avec les règles d'incompatibilité de la zone et avec les
   permis déjà en place sur la période.
3. **Décision automatique** : si une combinaison critique est
   détectée, l'autorisation est refusée avant même que les travaux
   commencent ; sinon, le permis est délivré en PDF avec ses risques
   et ses mesures de prévention.
""")

    st.subheader("⚡ Comprendre en dix secondes : le scénario guidé")
    st.markdown(
        "Le jeu de démonstration contient déjà un permis de "
        "**nettoyage** actif dans la **zone de stockage** le "
        "**24 novembre 2026**. Cliquez : l'outil va demander un permis "
        "de **travaux à chaud** (soudure) dans la même zone, le même "
        "jour… et le refuser.")
    if st.button("▶ Lancer le scénario guidé", type="primary"):
        resultat = lancer_scenario_guide()
        afficher_resultat(resultat)

    st.markdown("---")
    st.subheader("Conçu par")
    st.markdown(
        """
**Alicia Joyce Olama**, ingénieure QHSE, conceptrice de l'outil.

Ce progiciel est issu de son projet de fin d'études d'ingénieure
QHSE : une analyse préliminaire des risques complète d'un site
industriel fictif de démonstration, transformée en contrôles
automatiques de délivrance des permis de travail. La présente
version web est une démonstration publique, construite sur des
données entièrement fictives ; la version de bureau complète
(registre des permis, chaîne de validation par rôles, rapports)
existe et peut être présentée sur demande.

📧 Contact : **olamaaliciajoyce@gmail.com**
""")

# ----------------------------------------------------------------------
# Page Demande de permis
# ----------------------------------------------------------------------
elif page == "Demande de permis":
    st.title("📝 Demande de permis de travail")

    def charger_scenario():
        st.session_state.f_zone = svc.nom_zone(SCENARIO_GUIDE["zone_id"])
        st.session_state.f_activite = SCENARIO_GUIDE["activite"]
        st.session_state.f_debut = date(2026, 11, 24)
        st.session_state.f_fin = date(2026, 11, 24)
        st.session_state.f_demandeur = SCENARIO_GUIDE["demandeur"]
        st.session_state.f_description = SCENARIO_GUIDE["description"]

    st.button("⚡ Pré-remplir avec le scénario guidé (refus critique)",
              on_click=charger_scenario)
    st.caption(
        "Les deux permis de démonstration pré-chargés portent sur les "
        "24 et 25 novembre 2026 : choisissez ces dates pour les "
        "rencontrer.")

    col1, col2 = st.columns(2)
    with col1:
        nom_zone = st.selectbox("Zone", NOMS_ZONES, key="f_zone")
        activite = st.selectbox("Activité", NOMS_ACTIVITES, key="f_activite")
        demandeur = st.text_input("Demandeur", key="f_demandeur")
    with col2:
        date_debut = st.date_input("Date de début", value=DATE_DEMO,
                                   key="f_debut")
        date_fin = st.date_input("Date de fin", value=DATE_DEMO, key="f_fin")
    description = st.text_area("Description des travaux",
                               key="f_description")

    if st.button("Évaluer la demande", type="primary"):
        if date_fin < date_debut:
            st.warning("La date de fin précède la date de début : "
                       "corrigez la période demandée.")
        else:
            resultat = svc.evaluer_demande(
                ZONE_PAR_NOM[nom_zone], activite,
                date_debut.isoformat(), date_fin.isoformat(),
                demandeur=demandeur, description=description,
                registre_session=st.session_state.registre_session)
            st.session_state.dernier_resultat = resultat
            if resultat["autorisation_accordee"]:
                permis = svc.enregistrer_permis_session(
                    resultat, st.session_state.registre_session)
                st.session_state.dernier_permis = permis
                st.session_state.dernier_pdf = svc.generer_pdf_permis(
                    permis, resultat)
            else:
                st.session_state.dernier_permis = None
                st.session_state.dernier_pdf = None

    if st.session_state.dernier_resultat is not None:
        st.markdown("---")
        afficher_resultat(st.session_state.dernier_resultat,
                          st.session_state.dernier_permis,
                          st.session_state.dernier_pdf)

    if st.session_state.registre_session:
        st.markdown("---")
        st.subheader("Permis accordés pendant votre session")
        st.dataframe(
            pd.DataFrame(st.session_state.registre_session)[
                ["id", "zone", "activite", "date_debut", "date_fin",
                 "demandeur", "niveau_risque"]],
            hide_index=True, use_container_width=True)
        st.caption(
            "Ces permis occupent leur zone : une nouvelle demande "
            "incompatible sur la même période sera refusée, comme le "
            "ferait le logiciel en conditions réelles.")

# ----------------------------------------------------------------------
# Page Tableau de bord
# ----------------------------------------------------------------------
elif page == "Tableau de bord":
    st.title("📊 Le jeu de données de démonstration")
    bord = svc.tableau_de_bord()

    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Zones", bord["nb_zones"])
    col2.metric("Activités", bord["nb_activites"])
    col3.metric("Risques APR cartographiés", bord["total_risques_apr"])
    col4.metric("Incompatibilités globales",
                bord["nb_incompatibilites_globales"])

    st.subheader("Risques identifiés par zone")
    df_zones = pd.DataFrame(bord["par_zone"])
    st.bar_chart(df_zones.set_index("zone")["nb_risques"])
    st.dataframe(df_zones, hide_index=True, use_container_width=True)

    st.subheader("Répartition des risques par niveau d'évaluation (APR)")
    df_rep = pd.DataFrame(
        [{"Niveau": niveau, "Nombre de risques": nombre}
         for niveau, nombre in
         sorted(bord["repartition_risques"].items(),
                key=lambda x: -x[1])])
    st.bar_chart(df_rep.set_index("Niveau")["Nombre de risques"])
    st.dataframe(df_rep, hide_index=True, use_container_width=True)

    st.subheader("Permis pré-chargés dans la démonstration")
    precharges = svc.permis_precharges()
    if precharges:
        st.dataframe(
            pd.DataFrame(precharges)[
                ["id", "zone", "activite", "date_debut", "date_fin",
                 "statut", "demandeur"]],
            hide_index=True, use_container_width=True)
    st.caption(
        "C'est le permis DEMO-002 (nettoyage, zone de stockage, "
        "24 novembre 2026) qui provoque le refus du scénario guidé.")
