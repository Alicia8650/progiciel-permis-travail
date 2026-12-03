# utils/pdf_generator.py
"""
Module pour la génération des permis de travail au format PDF.
Version restructurée et simplifiée pour le progiciel de gestion des permis de travail en minoterie.
"""
try:
    from reportlab.pdfgen import canvas
    from reportlab.lib.pagesizes import letter, A4
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
    from reportlab.lib.styles import getSampleStyleSheet
    HAS_REPORTLAB = True
except ImportError:
    print("ATTENTION: reportlab non installé - génération PDF désactivée")
    HAS_REPORTLAB = False
    canvas = None
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, 
    PageBreak, KeepTogether
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.units import cm, mm
from reportlab.pdfgen import canvas
from datetime import datetime
from pathlib import Path
import logging
from typing import Dict, Optional, Union, List

logger = logging.getLogger(__name__)

class PDFStyles:
    """Gestionnaire des styles pour les PDF."""
    
    def __init__(self):
        self.styles = getSampleStyleSheet()
        self._create_custom_styles()
    
    def _create_custom_styles(self):
        """Crée les styles personnalisés."""
        
        # Titre principal
        self.styles.add(ParagraphStyle(
            name='TitrePermis',
            parent=self.styles['Heading1'],
            fontSize=16,
            alignment=TA_CENTER,
            spaceAfter=20,
            textColor=colors.darkblue,
            fontName='Helvetica-Bold'
        ))
        
        # Titre de section
        self.styles.add(ParagraphStyle(
            name='TitreSection',
            parent=self.styles['Heading2'],
            fontSize=12,
            alignment=TA_LEFT,
            spaceAfter=10,
            spaceBefore=15,
            textColor=colors.darkblue,
            fontName='Helvetica-Bold',
            backColor=colors.lightblue,
            borderWidth=1,
            borderPadding=5
        ))
        
        # Sous-titre
        self.styles.add(ParagraphStyle(
            name='SousTitre',
            parent=self.styles['Heading3'],
            fontSize=10,
            alignment=TA_LEFT,
            spaceAfter=6,
            spaceBefore=8,
            textColor=colors.darkred,
            fontName='Helvetica-Bold'
        ))
        
        # Texte normal
        self.styles.add(ParagraphStyle(
            name='TexteNormal',
            parent=self.styles['BodyText'],
            fontSize=9,
            alignment=TA_LEFT,
            spaceAfter=4,
            fontName='Helvetica'
        ))
        
        # Texte important
        self.styles.add(ParagraphStyle(
            name='TexteImportant',
            parent=self.styles['BodyText'],
            fontSize=9,
            alignment=TA_LEFT,
            spaceAfter=4,
            fontName='Helvetica-Bold',
            textColor=colors.darkred
        ))
        
        # Alerte
        self.styles.add(ParagraphStyle(
            name='Alerte',
            parent=self.styles['BodyText'],
            fontSize=10,
            alignment=TA_CENTER,
            spaceAfter=10,
            spaceBefore=10,
            textColor=colors.red,
            fontName='Helvetica-Bold',
            borderWidth=2,
            borderColor=colors.red,
            borderPadding=8,
            backColor=colors.mistyrose
        ))

class PDFCanvas(canvas.Canvas):
    """Canvas personnalisé avec en-tête et pied de page."""
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.page_count = 0
        self.permis_id = ""
        self.title = "PERMIS DE TRAVAIL EN MINOTERIE"
    
    def showPage(self):
        self.page_count += 1
        self._draw_header()
        self._draw_footer()
        super().showPage()
    
    def _draw_header(self):
        """Dessine l'en-tête."""
        # Titre centré
        self.setFont("Helvetica-Bold", 14)
        title_width = self.stringWidth(self.title, "Helvetica-Bold", 14)
        self.drawString((A4[0] - title_width) / 2, A4[1] - 2*cm, self.title)
        
        # N° de permis à droite
        if self.permis_id:
            self.setFont("Helvetica", 10)
            self.drawRightString(A4[0] - 2*cm, A4[1] - 2*cm, f"N° {self.permis_id}")
        
        # Ligne de séparation
        self.setStrokeColor(colors.black)
        self.setLineWidth(1)
        self.line(2*cm, A4[1] - 2.5*cm, A4[0] - 2*cm, A4[1] - 2.5*cm)
    
    def _draw_footer(self):
        """Dessine le pied de page."""
        # Ligne de séparation
        self.setStrokeColor(colors.gray)
        self.setLineWidth(0.5)
        self.line(2*cm, 2*cm, A4[0] - 2*cm, 2*cm)
        
        # Date de génération
        self.setFont("Helvetica", 8)
        date_text = f"Généré le {datetime.now().strftime('%d/%m/%Y à %H:%M')}"
        self.drawString(2*cm, 1.5*cm, date_text)
        
        # Numéro de page
        self.drawRightString(A4[0] - 2*cm, 1.5*cm, f"Page {self.page_count}")

class PDFContent:
    """Gestionnaire du contenu des PDF."""
    
    def __init__(self, styles: PDFStyles):
        self.styles = styles
    
    def create_header_section(self, permis_data: Dict) -> List:
        """Crée la section d'en-tête du permis."""
        elements = []
        
        # Statut du permis
        statut = permis_data.get('statut', 'brouillon').upper()
        criticite = permis_data.get('criticite_max', 0)
        
        # Déterminer la couleur du statut
        if statut == 'VALIDÉ':
            if criticite >= 8:
                status_text = f"🔴 PERMIS VALIDÉ - CRITICITÉ CRITIQUE ({criticite}/9)"
            elif criticite >= 6:
                status_text = f"🟠 PERMIS VALIDÉ - CRITICITÉ ÉLEVÉE ({criticite}/9)"
            else:
                status_text = f"🟢 PERMIS VALIDÉ - CRITICITÉ MODÉRÉE ({criticite}/9)"
        else:
            status_text = f"📝 PERMIS EN {statut}"
        
        status_para = Paragraph(status_text, self.styles.styles['Alerte'])
        elements.append(status_para)
        elements.append(Spacer(1, 1*cm))
        
        return elements
    
    def create_info_table(self, permis_data: Dict) -> List:
        """Crée le tableau des informations principales."""
        elements = []
        
        # Données du tableau
        info_data = [
            ["N° PERMIS", permis_data.get('id', 'N/A')],
            ["OPÉRATEUR", permis_data.get('operateur', 'N/A')],
            ["DÉLIVRÉ PAR", permis_data.get('delivre_par', 'N/A')],
            ["ACTIVITÉ", permis_data.get('activite_nom', permis_data.get('activite', 'N/A'))],
            ["ZONE", permis_data.get('zone_nom', permis_data.get('zone', 'N/A'))],
            ["PÉRIODE", f"Du {permis_data.get('date_debut', 'N/A')} au {permis_data.get('date_fin', 'N/A')}"],
            ["HORAIRES", f"De {permis_data.get('heure_debut', 'N/A')} à {permis_data.get('heure_fin', 'N/A')}"],
            ["DATE CRÉATION", permis_data.get('date_creation', datetime.now().strftime('%d/%m/%Y'))]
        ]
        
        # Créer le tableau
        table = Table(info_data, colWidths=[5*cm, 10*cm])
        table.setStyle(TableStyle([
            ('FONTNAME', (0,0), (0,-1), 'Helvetica-Bold'),
            ('FONTNAME', (1,0), (1,-1), 'Helvetica'),
            ('FONTSIZE', (0,0), (-1,-1), 10),
            ('ALIGN', (0,0), (-1,-1), 'LEFT'),
            ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
            ('GRID', (0,0), (-1,-1), 1, colors.black),
            ('BACKGROUND', (0,0), (0,-1), colors.lightgrey),
            ('LEFTPADDING', (0,0), (-1,-1), 8),
            ('RIGHTPADDING', (0,0), (-1,-1), 8),
            ('TOPPADDING', (0,0), (-1,-1), 6),
            ('BOTTOMPADDING', (0,0), (-1,-1), 6),
        ]))
        
        elements.append(table)
        elements.append(Spacer(1, 1*cm))
        
        return elements
    
    def create_description_section(self, permis_data: Dict) -> List:
        """Crée la section de description."""
        elements = []
        
        title = Paragraph("1. DESCRIPTION DE L'ACTIVITÉ", self.styles.styles['TitreSection'])
        elements.append(title)
        
        description = permis_data.get('description', 'Description non fournie')
        desc_para = Paragraph(description, self.styles.styles['TexteNormal'])
        elements.append(desc_para)
        elements.append(Spacer(1, 0.5*cm))
        
        return elements
    
    def create_risks_section(self, permis_data: Dict) -> List:
        """Crée la section des risques."""
        elements = []
        
        title = Paragraph("2. ÉVALUATION DES RISQUES", self.styles.styles['TitreSection'])
        elements.append(title)
        
        # Niveau de criticité global
        criticite_max = permis_data.get('criticite_max', 0)
        if criticite_max > 0:
            criticite_text = f"<b>Niveau de criticité maximal :</b> {criticite_max}/9"
            if criticite_max >= 8:
                criticite_text += " - ⚠️ NIVEAU CRITIQUE"
            elif criticite_max >= 6:
                criticite_text += " - ⚡ NIVEAU ÉLEVÉ"
            elif criticite_max >= 4:
                criticite_text += " - 🟡 NIVEAU MODÉRÉ"
            else:
                criticite_text += " - 🟢 NIVEAU FAIBLE"
            
            criticite_para = Paragraph(criticite_text, self.styles.styles['TexteImportant'])
            elements.append(criticite_para)
            elements.append(Spacer(1, 0.3*cm))
        
        # Risques identifiés
        risques = permis_data.get('risques', [])
        if risques:
            subtitle = Paragraph("Risques identifiés :", self.styles.styles['SousTitre'])
            elements.append(subtitle)
            
            for i, risque in enumerate(risques, 1):
                risk_text = f"{i}. {risque}"
                risk_para = Paragraph(risk_text, self.styles.styles['TexteNormal'])
                elements.append(risk_para)
            
            elements.append(Spacer(1, 0.3*cm))
        
        # Conséquences
        consequences = permis_data.get('consequences', [])
        if consequences and len(consequences) == len(risques):
            subtitle = Paragraph("Conséquences potentielles :", self.styles.styles['SousTitre'])
            elements.append(subtitle)
            
            for i, consequence in enumerate(consequences, 1):
                cons_text = f"{i}. {consequence}"
                cons_para = Paragraph(cons_text, self.styles.styles['TexteNormal'])
                elements.append(cons_para)
            
            elements.append(Spacer(1, 0.5*cm))
        
        return elements
    
    def create_prevention_section(self, permis_data: Dict) -> List:
        """Crée la section des mesures de prévention."""
        elements = []
        
        title = Paragraph("3. MESURES DE PRÉVENTION", self.styles.styles['TitreSection'])
        elements.append(title)
        
        mesures = permis_data.get('mesures_prevention', [])
        if mesures:
            for i, mesure in enumerate(mesures, 1):
                mesure_text = f"• {mesure}"
                mesure_para = Paragraph(mesure_text, self.styles.styles['TexteNormal'])
                elements.append(mesure_para)
        else:
            no_mesure = Paragraph("Aucune mesure spécifique requise", self.styles.styles['TexteNormal'])
            elements.append(no_mesure)
        
        elements.append(Spacer(1, 0.5*cm))
        
        return elements
    
    def create_incompatibilities_section(self, permis_data: Dict) -> List:
        """Crée la section des incompatibilités."""
        elements = []
        
        title = Paragraph("4. ACTIVITÉS INCOMPATIBLES", self.styles.styles['TitreSection'])
        elements.append(title)
        
        incompatibilites = permis_data.get('activites_incompatibles', [])
        if incompatibilites:
            warning = Paragraph("⚠️ Les activités suivantes ne peuvent PAS être exercées simultanément :", 
                              self.styles.styles['TexteImportant'])
            elements.append(warning)
            elements.append(Spacer(1, 0.2*cm))
            
            for incomp in incompatibilites:
                if incomp.strip():  # Ignorer les chaînes vides
                    incomp_text = f"• {incomp}"
                    incomp_para = Paragraph(incomp_text, self.styles.styles['TexteNormal'])
                    elements.append(incomp_para)
        else:
            no_incomp = Paragraph("Aucune activité incompatible identifiée", self.styles.styles['TexteNormal'])
            elements.append(no_incomp)
        
        elements.append(Spacer(1, 0.5*cm))
        
        return elements
    
    def create_emergency_section(self) -> List:
        """Crée la section des procédures d'urgence."""
        elements = []
        
        title = Paragraph("5. PROCÉDURES D'URGENCE", self.styles.styles['TitreSection'])
        elements.append(title)
        
        emergency_text = """
        <b>En cas d'incident :</b><br/>
        1. Arrêter immédiatement les travaux<br/>
        2. Sécuriser la zone<br/>
        3. Alerter le responsable sécurité<br/>
        4. Si nécessaire, déclencher l'alarme<br/>
        5. Évacuer selon les consignes affichées<br/>
        <br/>
        <b>Numéros d'urgence :</b><br/>
        • Pompiers : 18<br/>
        • SAMU : 15<br/>
        • Responsable sécurité : [À COMPLÉTER]
        """
        
        emergency_para = Paragraph(emergency_text, self.styles.styles['TexteNormal'])
        elements.append(emergency_para)
        elements.append(Spacer(1, 0.5*cm))
        
        return elements
    
    def create_validation_section(self, permis_data: Dict) -> List:
        """Crée la section de validation et signatures."""
        elements = []
        
        title = Paragraph("6. VALIDATION ET SIGNATURES", self.styles.styles['TitreSection'])
        elements.append(title)
        
        # Vérifications
        verif_title = Paragraph("Vérifications :", self.styles.styles['SousTitre'])
        elements.append(verif_title)
        
        consignes_ok = permis_data.get('consignes_securite_ok', False)
        check_symbol = "☑" if consignes_ok else "☐"
        
        verifications = [
            "Les consignes de sécurité ont été comprises et acceptées",
            "Les équipements de protection sont disponibles",
            "Les mesures de prévention sont mises en place",
            "La zone de travail est sécurisée"
        ]
        
        for verif in verifications:
            verif_text = f"{check_symbol} {verif}"
            verif_para = Paragraph(verif_text, self.styles.styles['TexteNormal'])
            elements.append(verif_para)
        
        elements.append(Spacer(1, 0.5*cm))
        
        # Signatures
        signature_title = Paragraph("Signatures :", self.styles.styles['SousTitre'])
        elements.append(signature_title)
        
        signature_data = [
            ["RÔLE", "NOM", "SIGNATURE", "DATE"],
            ["Opérateur", permis_data.get('operateur', ''), "_" * 20, "___/___/___"],
            ["Responsable", permis_data.get('delivre_par', ''), "_" * 20, "___/___/___"]
        ]
        
        signature_table = Table(signature_data, colWidths=[3*cm, 5*cm, 4*cm, 3*cm])
        signature_table.setStyle(TableStyle([
            ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
            ('FONTSIZE', (0,0), (-1,-1), 9),
            ('ALIGN', (0,0), (-1,-1), 'CENTER'),
            ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
            ('GRID', (0,0), (-1,-1), 1, colors.black),
            ('BACKGROUND', (0,0), (-1,0), colors.lightgrey),
            ('TOPPADDING', (0,0), (-1,-1), 10),
            ('BOTTOMPADDING', (0,0), (-1,-1), 10),
        ]))
        
        elements.append(signature_table)
        elements.append(Spacer(1, 0.5*cm))
        
        # Note finale
        note_text = """
        <b>IMPORTANT :</b> Ce permis doit être conservé sur le lieu de travail pendant 
        toute la durée des interventions. Toute modification des conditions nécessite 
        une nouvelle autorisation.
        """
        
        note_para = Paragraph(note_text, self.styles.styles['TexteImportant'])
        elements.append(note_para)
        
        return elements

class PDFGenerator:
    """
    Générateur principal de PDF pour les permis de travail.
    """
    
    def __init__(self, output_dir: Union[str, Path] = "exports"):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        # Initialisation des composants
        self.styles = PDFStyles()
        self.content = PDFContent(self.styles)
        
        # Configuration
        self.page_size = A4
        self.margins = 2 * cm
    
    def generate_permis_pdf(self, permis_data: Dict, filename: Optional[str] = None) -> Path:
        """
        Génère un PDF pour un permis de travail.
        
        Args:
            permis_data: Données du permis
            filename: Nom du fichier (optionnel)
            
        Returns:
            Chemin vers le PDF généré
        """
        try:
            # Nom du fichier
            if not filename:
                timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
                permis_id = permis_data.get('id', timestamp)
                filename = f"permis_{permis_id}.pdf"
            
            output_path = self.output_dir / filename
            
            # Canvas factory pour personnaliser
            def make_canvas(canvas_file):
                canvas_obj = PDFCanvas(canvas_file, pagesize=self.page_size)
                canvas_obj.permis_id = permis_data.get('id', '')
                return canvas_obj
            
            # Créer le document
            doc = SimpleDocTemplate(
                str(output_path),
                pagesize=self.page_size,
                leftMargin=self.margins,
                rightMargin=self.margins,
                topMargin=3*cm,  # Espace pour en-tête
                bottomMargin=3*cm,  # Espace pour pied de page
                canvasmaker=make_canvas
            )
            
            # Construire le contenu
            story = []
            
            # 1. En-tête avec statut
            story.extend(self.content.create_header_section(permis_data))
            
            # 2. Tableau des informations principales
            story.extend(self.content.create_info_table(permis_data))
            
            # 3. Description de l'activité
            story.extend(self.content.create_description_section(permis_data))
            
            # 4. Évaluation des risques
            story.extend(self.content.create_risks_section(permis_data))
            
            # 5. Mesures de prévention
            story.extend(self.content.create_prevention_section(permis_data))
            
            # 6. Activités incompatibles
            story.extend(self.content.create_incompatibilities_section(permis_data))
            
            # 7. Procédures d'urgence
            story.extend(self.content.create_emergency_section())
            
            # 8. Validation et signatures
            story.extend(self.content.create_validation_section(permis_data))
            
            # Générer le PDF
            doc.build(story)
            logger.info(f"PDF généré avec succès : {output_path}")
            
            return output_path
            
        except Exception as e:
            logger.error(f"Erreur lors de la génération du PDF : {str(e)}")
            raise
    
    def generate_multiple_permis(self, permis_list: List[Dict], 
                                output_dir: Optional[Union[str, Path]] = None) -> List[Path]:
        """
        Génère plusieurs PDF en lot.
        
        Args:
            permis_list: Liste des données de permis
            output_dir: Répertoire de sortie spécifique
            
        Returns:
            Liste des chemins des PDF générés
        """
        if output_dir:
            original_dir = self.output_dir
            self.output_dir = Path(output_dir)
            self.output_dir.mkdir(parents=True, exist_ok=True)
        
        generated_files = []
        
        try:
            for i, permis_data in enumerate(permis_list, 1):
                logger.info(f"Génération permis {i}/{len(permis_list)}")
                
                try:
                    pdf_path = self.generate_permis_pdf(permis_data)
                    generated_files.append(pdf_path)
                except Exception as e:
                    logger.error(f"Erreur permis {i} : {str(e)}")
            
            logger.info(f"Génération terminée : {len(generated_files)}/{len(permis_list)} PDF créés")
            
        finally:
            if output_dir:
                self.output_dir = original_dir
        
        return generated_files
    
    def validate_permis_data(self, permis_data: Dict) -> List[str]:
        """
        Valide les données d'un permis avant génération.
        
        Args:
            permis_data: Données à valider
            
        Returns:
            Liste des erreurs (vide si valide)
        """
        errors = []
        
        # Champs obligatoires
        required_fields = [
            'operateur', 'delivre_par', 'date_debut', 'date_fin',
            'activite', 'zone', 'description'
        ]
        
        for field in required_fields:
            # Vérifier aussi les variantes avec '_nom'
            field_variants = [field, f"{field}_nom"]
            if not any(permis_data.get(variant) for variant in field_variants):
                errors.append(f"Champ obligatoire manquant : {field}")
        
        # Validation des dates
        try:
            date_debut = permis_data.get('date_debut')
            date_fin = permis_data.get('date_fin')
            if date_debut and date_fin and date_debut > date_fin:
                errors.append("La date de fin doit être postérieure à la date de début")
        except Exception:
            errors.append("Format de date invalide")
        
        return errors

# Fonctions utilitaires
def create_sample_permis() -> Dict:
    """Crée un exemple de données de permis pour les tests."""
    return {
        "id": "PT-2024-001",
        "operateur": "ENTREPRISE DE MAINTENANCE ABC",
        "delivre_par": "Jean DUPONT",
        "date_creation": "15/05/2024",
        "statut": "validé",
        "date_debut": "15/05/2024",
        "date_fin": "17/05/2024",
        "heure_debut": "08:00",
        "heure_fin": "17:00",
        "activite": "Travail à chaud",
        "zone": "Zone 1 - Réception matières premières",
        "description": "Soudure sur support métallique du convoyeur principal",
        "consignes_securite_ok": True,
        "criticite_max": 8,
        "risques": [
            "Départ de feu/incendie",
            "Explosion", 
            "Inhalation de fumées"
        ],
        "consequences": [
            "Effets thermiques, dégradation matériel",
            "Dégâts majeurs, blessures graves",
            "Intoxication, irritation respiratoire"
        ],
        "mesures_prevention": [
            "Extincteur à proximité immédiate",
            "Zone dégagée de 5m autour du point de soudure",
            "Ventilation forcée",
            "Surveillant de sécurité désigné",
            "Port des EPI complets"
        ],
        "activites_incompatibles": [
            "Travaux électriques",
            "Travaux de nettoyage",
            "Manipulation de produits inflammables"
        ]
    }

# Tests et exemples
if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    
    try:
        print("=== Test du générateur PDF restructuré ===")
        
        # Initialiser le générateur
        pdf_gen = PDFGenerator()
        
        # Créer des données de test
        test_permis = create_sample_permis()
        
        # Valider les données
        errors = pdf_gen.validate_permis_data(test_permis)
        if errors:
            print(f"Erreurs de validation : {errors}")
        else:
            print("✓ Données valides")
        
        # Générer un PDF
        pdf_path = pdf_gen.generate_permis_pdf(test_permis, "test_permis.pdf")
        print(f"✓ PDF généré : {pdf_path}")
        
        # Test de génération multiple
        permis_list = [test_permis.copy() for _ in range(3)]
        for i, permis in enumerate(permis_list):
            permis['id'] = f"PT-2024-00{i+1}"
        
        batch_paths = pdf_gen.generate_multiple_permis(permis_list, "exports/batch")
        print(f"✓ Génération en lot : {len(batch_paths)} PDF créés")
        
        print("\n=== Tests terminés avec succès ===")
        
    except Exception as e:
        print(f"❌ Erreur lors des tests : {str(e)}")
        import traceback
        traceback.print_exc()