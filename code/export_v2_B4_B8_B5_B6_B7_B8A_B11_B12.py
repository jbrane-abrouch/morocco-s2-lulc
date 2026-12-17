"""Export GEE des bandes SUPPLEMENTAIRES (B5, B6, B7, B8A, B11, B12) pour la MEME grille que le dataset existant.

Règle d'or : tout est IDENTIQUE au script d'origine (points, buffer, EPSG, échelle, période, filtre nuages,
masque QA60, médiane) -> les masques déjà annotés restent valides. Seule la liste des bandes change.
B4 et B8 sont ré-exportées comme bandes de CONTRÔLE (vérification de l'alignement et de la reproductibilité).
Sortie : uint16 (réflectance x 10000), ~67 Mo par fichier, ~4 Go au total, dans un NOUVEAU dossier Drive.
"""
import ee
import time

ee.Authenticate()
ee.Initialize(project='YOUR_GEE_PROJECT')

# --- IDENTIQUE à l'original : copier ici votre dictionnaire `categories` complet ---
categories = {
    "Urbain_Dense": [
        [-7.61, 33.58], [-6.83, 34.02], [-7.99, 31.63], [-5.81, 35.77], [-5.00, 34.03],
        [-5.53, 33.89], [-1.91, 34.68], [-9.23, 32.29], [-2.48, 34.85], [-5.36, 35.57]
    ],
    "Agriculture_Irriguee": [
        [-6.31, 34.50], [-2.32, 34.92], [-6.62, 32.35], [-9.42, 30.25], [-8.15, 31.65],
        [-5.35, 33.95], [-6.15, 35.15], [-8.42, 32.85], [-2.35, 35.05], [-6.35, 32.33]
    ],
    "Foret_et_Montagne": [
        [-5.11, 33.52], [-6.52, 34.15], [-5.22, 33.43], [-5.13, 35.13], [-9.35, 30.50],
        [-4.56, 34.91], [-6.01, 33.42], [-5.95, 32.86], [-4.33, 34.11], [-5.45, 35.20]
    ],
    "Desert_et_Sol_Nu": [
        [-3.98, 31.10], [-5.72, 29.82], [-13.20, 27.15], [-11.67, 26.74], [-7.97, 29.74],
        [-5.83, 30.33], [-11.10, 28.43], [-12.92, 27.94], [-4.12, 30.20], [-6.20, 29.50]
    ],
    "Zones_Humides_Eau": [
        [-6.66, 34.26], [-9.61, 30.41], [-6.28, 34.87], [-2.23, 35.11], [-5.27, 35.61],
        [-6.58, 32.12], [-8.18, 31.52], [-9.12, 30.85], [-5.50, 33.10], [-4.80, 32.50]
    ],
    "Littoral_et_Ports": [
        [-15.85, 23.70], [-10.11, 29.74], [-5.93, 35.75], [-9.79, 31.35], [-10.04, 29.58],
        [-7.50, 33.60], [-8.50, 33.00], [-11.00, 28.50], [-14.50, 25.50], [-2.90, 35.20]
    ]
}

SCALE = 10
BUFFER_RADIUS = 10240
EPSG = 'EPSG:3857'

# Ordre FIXE des bandes exportées (à ne pas changer : le notebook d'entraînement s'appuie dessus)
EXPORT_BANDS = ['B4', 'B8',                       # contrôle (déjà dans votre base)
                'B5', 'B6', 'B7', 'B8A',          # red-edge / NIR étroit (20 m -> rééchantillonné à 10 m)
                'B11', 'B12']                     # SWIR (20 m -> rééchantillonné à 10 m)
OUT_FOLDER = 'DATASET_PHD_MAROC_2048_EXT'         # NOUVEAU dossier : ne touche pas à l'ancien


def mask_s2_clouds(image):                        # IDENTIQUE à l'original
    qa = image.select('QA60')
    cloudBitMask = 1 << 10
    cirrusBitMask = 1 << 11
    mask = qa.bitwiseAnd(cloudBitMask).eq(0).And(qa.bitwiseAnd(cirrusBitMask).eq(0))
    return image.updateMask(mask)


def export_zone(coords, name, category):
    point = ee.Geometry.Point(coords).transform(EPSG)          # IDENTIQUE
    roi = point.buffer(BUFFER_RADIUS).bounds()                 # IDENTIQUE

    s2 = ee.ImageCollection('COPERNICUS/S2_SR_HARMONIZED') \
           .filterBounds(roi) \
           .filterDate('2024-01-01', '2024-12-31') \
           .filter(ee.Filter.lt('CLOUDY_PIXEL_PERCENTAGE', 20)) \
           .map(mask_s2_clouds) \
           .median()                                            # IDENTIQUE

    final_img = s2.select(EXPORT_BANDS).clip(roi).round().toUint16()

    task = ee.batch.Export.image.toDrive(
        image=final_img,
        description=f"EXT_{category}_{name}",
        folder=OUT_FOLDER,
        fileNamePrefix=f"{category}_{name}",                   # MÊME nom que l'ancien tif => mêmes paires avec les masques
        region=roi.getInfo()['coordinates'],
        scale=SCALE,
        crs=EPSG,
        maxPixels=1e9,
        fileFormat='GeoTIFF'
    )
    task.start()
    print(f"🛰️ Export lancé : {category}_{name}")


def task_summary():
    """Appeler à tout moment pour suivre l'avancement."""
    from collections import Counter
    states = Counter(t.state for t in ee.batch.Task.list() if (t.config.get('description') or '').startswith('EXT_'))
    print(dict(states))


if __name__ == '__main__':
    print("Démarrage des exportations (bandes supplémentaires)...")
    for cat, points in categories.items():
        for i, pt in enumerate(points):
            export_zone(pt, f"P{i:02d}", cat)
            time.sleep(1)
    print("Tâches lancées. Suivi : task_summary()  ou  https://code.earthengine.google.com/tasks")
