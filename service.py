"""
Couche service de la version web de démonstration du progiciel de
permis de travail.

Cette couche encapsule le moteur du logiciel de bureau consolidé
(DataManager, RiskEvaluator, CompatibilityManager, PDFGenerator,
copiés à l'identique dans le paquet ``moteur``) et expose des
fonctions simples, sans aucune dépendance à Streamlit ni à PyQt :

- consultation des zones et des activités du jeu de démonstration ;
- évaluation complète d'une demande de permis, avec exactement la
  même règle de décision que le logiciel de bureau : le contrôle
  complet de compatibilité décide, un conflit CRITIQUE refuse
  l'autorisation ;
- registre de session : les permis accordés pendant une session
  occupent leur zone et bloquent, dans la même session, toute demande
  incompatible qui chevauche leur période (même règle que le contrôle
  des permis existants du bureau) ;
- génération du permis en PDF avec le générateur d'origine ;
- tableau de bord du jeu de données de démonstration.

Toutes les données sont fictives (jeu de démonstration du progiciel).
Aucune donnée réelle n'est lue ni écrite par cette couche.
"""

import shutil
import tempfile
from datetime import datetime
from pathlib import Path

from moteur.compatibility import CompatibilityManager
from moteur.data_manager import DataManager
from moteur.pdf_generator import PDFGenerator
from moteur.risk_evaluator import RiskEvaluator

RACINE = Path(__file__).resolve().parent
DONNEES_DEFAUT = RACINE / "data"

# Scénario guidé de démonstration : le permis fictif DEMO-002 déclare
# un Nettoyage actif dans la zone de stockage (zone 1) le 2026-11-24.
# Une demande de Travaux a chaud le même jour dans cette zone doit
# donc être refusée en conflit CRITIQUE. C'est le scénario de
# référence du progiciel, vérifié par la suite de tests du bureau.
SCENARIO_GUIDE = {
    "zone_id": 1,
    "activite": "Travaux a chaud",
    "date_debut": "2026-11-24",
    "date_fin": "2026-11-24",
    "demandeur": "Visiteur (scénario guidé)",
    "description": "Soudure sur un support métallique dans la zone de stockage.",
}


class ServicePermis:
    """Service d'évaluation des demandes de permis (démonstration)."""

    def __init__(self, dossier_donnees=None):
        """
        Initialise le moteur sur une copie temporaire des données.

        Le DataManager crée ses sous-dossiers (exports, backups) dans
        le dossier de données : on travaille donc toujours sur une
        copie placée dans un répertoire temporaire, pour ne jamais
        écrire dans le paquet déployé.
        """
        source = Path(dossier_donnees) if dossier_donnees else DONNEES_DEFAUT
        self._tmp = Path(tempfile.mkdtemp(prefix="permis_web_"))
        self.dossier_donnees = self._tmp / "data"
        shutil.copytree(source, self.dossier_donnees)

        self.dm = DataManager(str(self.dossier_donnees))
        self.cm = CompatibilityManager(self.dm)
        self.re = RiskEvaluator(self.dm)

    # ------------------------------------------------------------------
    # Données de référence
    # ------------------------------------------------------------------
    def lister_zones(self):
        """Zones du jeu de démonstration."""
        zones = []
        for z in self.dm.get_zones():
            zones.append({
                "id": int(z["id"]),
                "nom": z.get("nom", ""),
                "description": z.get("description", ""),
                "caracteristiques": z.get("caracteristiques", ""),
                "niveau_dangerosite": z.get("niveau_dangerosite", ""),
            })
        return zones

    def lister_activites(self):
        """Activités du jeu de démonstration."""
        activites = []
        for a in self.dm.get_activites():
            activites.append({
                "id": int(a["id"]),
                "nom": a.get("nom", ""),
                "description": a.get("description", ""),
            })
        return activites

    def nom_zone(self, zone_id):
        zone = self.dm.get_zone_by_id(zone_id)
        return zone.get("nom", "") if zone else ""

    def permis_precharges(self):
        """
        Permis actifs livrés avec le jeu de démonstration.

        Lecture directe du fichier des permis actifs : c'est ce même
        fichier que le contrôle de compatibilité consulte pour
        détecter les conflits.
        """
        df = self.dm.permis_actifs
        if df is None or df.empty:
            return []
        permis = []
        for _, ligne in df.iterrows():
            permis.append({
                "id": str(ligne.get("id", "")),
                "zone_id": int(ligne.get("zone_id", 0)),
                "zone": self.nom_zone(ligne.get("zone_id", "")),
                "activite": str(ligne.get("activites", "")),
                "date_debut": str(ligne.get("date_debut", "")),
                "date_fin": str(ligne.get("date_fin", "")),
                "statut": str(ligne.get("statut", "")),
                "demandeur": str(ligne.get("responsable", "")),
            })
        return permis

    # ------------------------------------------------------------------
    # Tableau de bord
    # ------------------------------------------------------------------
    def tableau_de_bord(self):
        """Statistiques et répartition des risques du jeu de données."""
        stats = self.dm.get_statistics()
        repartition = {}
        par_zone = []
        total_risques = 0
        for zone in self.lister_zones():
            df = self.dm.get_zone_data(zone["id"])
            nb = 0 if df is None else len(df)
            total_risques += nb
            par_zone.append({
                "zone": zone["nom"],
                "niveau_dangerosite": zone["niveau_dangerosite"],
                "nb_risques": nb,
            })
            if df is not None and "evaluation" in df.columns:
                for niveau, compte in df["evaluation"].value_counts().items():
                    cle = str(niveau)
                    repartition[cle] = repartition.get(cle, 0) + int(compte)
        return {
            "nb_zones": stats.get("nb_zones", 0),
            "nb_activites": stats.get("nb_activites", 0),
            "nb_incompatibilites_globales": stats.get("nb_incompatibilites", 0),
            "nb_permis_precharges": stats.get("nb_permis_actifs", 0),
            "total_risques_apr": total_risques,
            "repartition_risques": repartition,
            "par_zone": par_zone,
        }

    # ------------------------------------------------------------------
    # Évaluation d'une demande
    # ------------------------------------------------------------------
    def _conflits_registre_session(self, zone_id, activite_nom,
                                   date_debut, date_fin, registre_session):
        """
        Conflits avec les permis accordés plus tôt dans la session.

        Même règle que le contrôle bureau des permis existants : même
        zone, périodes qui se chevauchent, et activité du permis en
        place incompatible avec l'activité demandée.
        """
        if not registre_session:
            return []
        incompatibles = set(
            self.cm.get_activites_incompatibles(activite_nom, zone_id))
        conflits = []
        for permis in registre_session:
            if int(permis["zone_id"]) != int(zone_id):
                continue
            chevauche = (str(permis["date_debut"]) <= str(date_fin)
                         and str(permis["date_fin"]) >= str(date_debut))
            if chevauche and permis["activite"] in incompatibles:
                conflits.append({
                    "permis_id": permis["id"],
                    "activite_conflictuelle": permis["activite"],
                    "operateur": permis.get("demandeur", ""),
                    "periode_existante": (
                        f"{permis['date_debut']} au {permis['date_fin']}"),
                    "severite": "CRITIQUE",
                    "origine": "session",
                })
        return conflits

    def evaluer_demande(self, zone_id, activite_nom, date_debut, date_fin,
                        demandeur="", description="", registre_session=None):
        """
        Évalue complètement une demande de permis.

        Compose, comme le logiciel de bureau, l'évaluation des risques
        APR (RiskEvaluator) et le contrôle complet de compatibilité
        (CompatibilityManager), puis ajoute les conflits éventuels
        avec le registre de session. La décision suit la règle du
        bureau : autorisation refusée si un conflit CRITIQUE existe.
        """
        date_debut = str(date_debut)
        date_fin = str(date_fin)

        risque = self.re.evaluate_complete_risks(zone_id, activite_nom)
        compat = self.cm.check_comprehensive_compatibility(
            zone_id, activite_nom, date_debut, date_fin)
        conflits_session = self._conflits_registre_session(
            zone_id, activite_nom, date_debut, date_fin, registre_session)

        conflits = list(compat.get("conflits_temporels", [])) + conflits_session
        niveau_conflit = compat.get("niveau_conflit", "AUCUN")
        if conflits_session:
            niveau_conflit = "CRITIQUE"
        accordee = bool(compat.get("autorisation_possible", False)) \
            and not conflits_session

        motifs = []
        for conflit in conflits:
            motifs.append(
                f"Conflit {conflit['severite']} avec le permis "
                f"{conflit['permis_id']} ({conflit['activite_conflictuelle']}, "
                f"période {conflit['periode_existante']}).")
        if accordee and niveau_conflit == "MODÉRÉ":
            motifs.append(
                "Incompatibilités théoriques présentes pour cette activité "
                "dans cette zone : coordination requise, autorisation possible.")

        return {
            "zone_id": int(zone_id),
            "zone": self.nom_zone(zone_id),
            "activite": activite_nom,
            "date_debut": date_debut,
            "date_fin": date_fin,
            "demandeur": demandeur,
            "description": description,
            "niveau_risque": risque.get("niveau_risque_global", ""),
            "score_risque": risque.get("score_risque", 0),
            "recommandations": risque.get("recommandations", []),
            "mesures_securite": risque.get("mesures_securite", []),
            "niveau_conflit": niveau_conflit,
            "autorisation_accordee": accordee,
            "motifs": motifs,
            "conflits": conflits,
            "incompatibilites_theoriques": [
                inc.get("activite_incompatible", "")
                for inc in compat.get("incompatibilites_theoriques", [])
            ],
        }

    # ------------------------------------------------------------------
    # Registre de session et PDF
    # ------------------------------------------------------------------
    def enregistrer_permis_session(self, resultat, registre_session):
        """
        Enregistre un permis accordé dans le registre de session.

        Le registre est la liste fournie par l'appelant (état de
        session Streamlit) : le permis y occupe sa zone pour les
        demandes suivantes de la même session.
        """
        permis = {
            "id": f"WEB-{len(registre_session) + 1:03d}",
            "zone_id": resultat["zone_id"],
            "zone": resultat["zone"],
            "activite": resultat["activite"],
            "date_debut": resultat["date_debut"],
            "date_fin": resultat["date_fin"],
            "demandeur": resultat["demandeur"] or "Demandeur de démonstration",
            "description": resultat["description"],
            "niveau_risque": resultat["niveau_risque"],
            "score_risque": resultat["score_risque"],
        }
        registre_session.append(permis)
        return permis

    def generer_pdf_permis(self, permis, resultat=None):
        """
        Génère le PDF du permis avec le générateur d'origine.

        Retourne le contenu binaire du PDF, prêt à télécharger.
        """
        risques_apr = self.dm.get_risks_for_activity(
            permis["zone_id"], permis["activite"])

        def _criticite_max():
            valeurs = []
            for r in risques_apr:
                try:
                    valeurs.append(int(r.get("criticite", 0)))
                except (TypeError, ValueError):
                    continue
            return max(valeurs) if valeurs else 0

        mesures = []
        if resultat:
            mesures = list(resultat.get("mesures_securite", []))
        for r in risques_apr:
            texte = r.get("mesures_prevention", "")
            if texte and texte not in mesures:
                mesures.append(texte)

        incompatibles = []
        if resultat:
            incompatibles = list(resultat.get("incompatibilites_theoriques", []))
        if not incompatibles:
            incompatibles = self.cm.get_activites_incompatibles(
                permis["activite"], permis["zone_id"])

        donnees_pdf = {
            "id": permis["id"],
            "operateur": permis["demandeur"],
            "delivre_par": "Délivrance automatique (démonstration web)",
            "date_creation": datetime.now().strftime("%d/%m/%Y"),
            "statut": "validé",
            "date_debut": permis["date_debut"],
            "date_fin": permis["date_fin"],
            "heure_debut": "",
            "heure_fin": "",
            "activite": permis["activite"],
            "zone": permis["zone"],
            "description": permis["description"],
            "criticite_max": _criticite_max(),
            "risques": [r.get("risques", "") for r in risques_apr],
            "consequences": [r.get("consequences", "") for r in risques_apr],
            "mesures_prevention": mesures,
            "activites_incompatibles": incompatibles,
        }
        generateur = PDFGenerator(output_dir=self._tmp / "pdf")
        chemin = generateur.generate_permis_pdf(
            donnees_pdf, f"permis_{permis['id']}.pdf")
        return Path(chemin).read_bytes()
