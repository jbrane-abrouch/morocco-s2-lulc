import ee
import time

# --- AUTHENTIFICATION ---
ee.Authenticate()
ee.Initialize(project='YOUR_GEE_PROJECT')

# --- CONFIGURATION DU DATASET ---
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

SCALE = 10  # 10m/pixel
BUFFER_RADIUS = 10240  # 10.24 km de rayon = 20.48 km de côté (2048 pixels * 10m)
EPSG = 'EPSG:3857'     # Projection métrique (Web Mercator)

# Fonction de masquage absolu des nuages (Bits 10 et 11 de QA60)
def mask_s2_clouds(image):
    qa = image.select('QA60')
    cloudBitMask = 1 << 10
    cirrusBitMask = 1 << 11
    mask = qa.bitwiseAnd(cloudBitMask).eq(0).And(qa.bitwiseAnd(cirrusBitMask).eq(0))
    return image.updateMask(mask)

def export_zone(coords, name, category):
    # 1. Création d'un carré parfait garanti à 2048x2048
    # On force la projection en EPSG:3857 avant de faire le buffer pour éviter la déformation terrestre
    point = ee.Geometry.Point(coords).transform(EPSG)
    roi = point.buffer(BUFFER_RADIUS).bounds()

    # 2. Collection S2 avec masquage binaire des nuages AVANT la médiane
    s2 = ee.ImageCollection('COPERNICUS/S2_SR_HARMONIZED') \
           .filterBounds(roi) \
           .filterDate('2024-01-01', '2024-12-31') \
           .filter(ee.Filter.lt('CLOUDY_PIXEL_PERCENTAGE', 20)) \
           .map(mask_s2_clouds) \
           .median()

    # 3. Calcul du NDVI
    ndvi = s2.normalizedDifference(['B8', 'B4']).rename('NDVI')

    # 4. Assemblage final et découpe stricte
    final_img = s2.select(['B4', 'B3', 'B2', 'B8']).addBands(ndvi).clip(roi)

    # 5. Exportation
    task = ee.batch.Export.image.toDrive(
        image=final_img.toFloat(),
        description=f"{category}_{name}",
        folder='DATASET_PHD_MAROC_2048',
        fileNamePrefix=f"{category}_{name}",
        region=roi.getInfo()['coordinates'],
        scale=SCALE,
        crs=EPSG, # Force l'export dans la projection métrique
        maxPixels=1e9,
        fileFormat='GeoTIFF'
    )
    task.start()
    print(f"🛰️ Export lancé : {category}_{name}")

# Lancement
print("Démarrage des tâches d'exportation...")
for cat, points in categories.items():
    for i, pt in enumerate(points):
        export_zone(pt, f"P{i:02d}", cat)
        time.sleep(1) # Pause allongée à 1s pour préserver l'API GEE
