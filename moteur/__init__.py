"""
Moteur métier du progiciel de permis de travail (version web).

Ce paquet contient des copies strictement identiques des modules de
logique métier pure du logiciel de bureau consolidé
(~/workspace/objectifs/recherche_publication/logiciel_consolide) :

- data_manager.py    : copie de core/data_manager.py
- risk_evaluator.py  : copie de core/risk_evaluator.py
- compatibility.py   : copie de core/compatibility.py
- pdf_generator.py   : copie de utils/pdf_generator.py

Ces modules ne dépendent d'aucune interface graphique (ni PyQt, ni
Streamlit) : uniquement pandas et reportlab. Ils sont copiés ici pour
que le paquet web soit autonome et déployable tel quel, sans modifier
le logiciel de bureau d'origine.
"""
