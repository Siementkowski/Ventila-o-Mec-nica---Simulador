"""
Bibliographic references used in feedback generation.
Keys are short identifiers used throughout feedback_generator.py.
"""

LITERATURE: dict = {
    "ARDSnet_2000": {
        "title": "Ventilation with Lower Tidal Volumes for Acute Lung Injury and ARDS",
        "journal": "NEJM 2000; 342:1301–1308",
        "doi": "10.1056/NEJM200005043421801",
        "summary": "VC 6 ml/kg reduz mortalidade de 39.8% → 31% vs 12 ml/kg. "
                   "Protocolo ARDSNet: Pplat ≤ 30 cmH2O, FiO2/PEEP ladder.",
    },
    "driving_pressure_2015": {
        "title": "Driving Pressure and Survival in the Acute Respiratory Distress Syndrome",
        "journal": "NEJM 2015; 372:747–755",
        "doi": "10.1056/NEJMsa1410639",
        "summary": "Driving pressure (Pplat − PEEP) é o parâmetro mais associado a sobrevida "
                   "na SDRA. Alvo: DP ≤ 15 cmH2O.",
    },
    "berlin_ards_2012": {
        "title": "Acute Respiratory Distress Syndrome — The Berlin Definition",
        "journal": "JAMA 2012; 307(23):2526–2533",
        "doi": "10.1001/jama.2012.5669",
        "summary": "SDRA leve P/F 200–300, moderada 100–200, grave <100. Início ≤ 7 dias "
                   "com opacidades bilaterais e exclusão de causa cardiogênica.",
    },
    "lungsafe_2016": {
        "title": "Epidemiology, Patterns of Care, and Mortality for Patients With ARDS in 50 Countries",
        "journal": "JAMA 2016; 315(8):788–800",
        "doi": "10.1001/jama.2016.0291",
        "summary": "LungSafe: 10% dos pacientes em UTI têm SDRA. Mortalidade 35–46%. "
                   "PEEP adequado aplicado em <35% dos casos moderados/graves.",
    },
    "prone_sdra": {
        "title": "Prone Positioning in Severe Acute Respiratory Distress Syndrome",
        "journal": "NEJM 2013; 368:2159–2168",
        "doi": "10.1056/NEJMoa1214103",
        "summary": "Pronação ≥ 16 h/dia em SDRA grave (P/F < 150) reduz mortalidade "
                   "de 32.8% → 16%. Indicado em SDRA grave refratária ao tratamento convencional.",
    },
    "gold_dpoc_2023": {
        "title": "Global Strategy for Prevention, Diagnosis and Management of COPD — GOLD 2023",
        "journal": "Global Initiative for COPD, 2023",
        "doi": "10.15326/jcopdf.2023.0451",
        "summary": "VNI preferencial em exacerbação com pH 7.25–7.35. Se IOT necessária: "
                   "FR baixa, I:E ≥ 1:3, hipercapnia permissiva tolerada se pH > 7.25.",
    },
    "ventilation_dpoc": {
        "title": "Invasive Mechanical Ventilation in COPD Exacerbations",
        "journal": "Intensive Care Med 2012; 38:577–587",
        "doi": "10.1007/s00134-012-2672-7",
        "summary": "FR 10–14 rpm, I:E 1:3 ou mais, PEEP extrínseco abaixo do auto-PEEP "
                   "medido. Hipercapnia permissiva aceitável enquanto pH > 7.20.",
    },
    "tce_guidelines_2017": {
        "title": "Guidelines for the Management of Severe Traumatic Brain Injury — 4th Edition",
        "journal": "Neurosurgery 2017; 80(1):6–15",
        "doi": "10.1093/neuros/nyx051",
        "summary": "PaCO2 alvo em TCE grave: 35–40 mmHg. Hipocapnia (<35) causa "
                   "vasoconstrição cerebral e isquemia secundária. Hipercapnia (>45) "
                   "aumenta PIC por vasodilatação.",
    },
    "weaning_2017": {
        "title": "An Official ATS/ACCP Clinical Practice Guideline: Weaning from Mechanical Ventilation",
        "journal": "Chest 2017; 151(1):238–249",
        "doi": "10.1016/j.chest.2016.06.001",
        "summary": "Ensaio de respiração espontânea com PSV baixo. Extubação indicada "
                   "se SpO2 ≥ 95% com FiO2 ≤ 0.4, PEEP ≤ 8, FR < 30, tosse eficaz.",
    },
    "gina_asma_2022": {
        "title": "Global Strategy for Asthma Management and Prevention — GINA 2022",
        "journal": "Global Initiative for Asthma, 2022",
        "doi": "10.37468/ginares",
        "summary": "Asma grave intubada: FR 8–12 rpm, I:E 1:4–1:5, hipercapnia permissiva "
                   "tolerada se pH > 7.20. Auto-PEEP é o maior risco — monitorar.",
    },
    "permissive_hypercapnia": {
        "title": "Permissive Hypercapnia — Role in Protective Lung Ventilatory Strategies",
        "journal": "Int Anesthesiol Clin 1997; 35(1):75–90",
        "doi": "10.1097/00004311-199703510-00007",
        "summary": "Hipercapnia permissiva (PaCO2 50–80 mmHg) tolerada em SDRA e asma "
                   "grave para reduzir pressões e VILI. Contraindidada em TCE e HIC.",
    },
}
