import os
import rasterio
import numpy as np
from PIL import Image

# Dossiers d'entrée et de sortie
input_dir = 'DATASET_PHD_MAROC_2048' # Dossier contenant vos .tif
output_dir = 'DATASET_PHD_MAROC_2048/IMAGES_POUR_LABELME'   # Dossier pour les .png

os.makedirs(output_dir, exist_ok=True)

for filename in os.listdir(input_dir):
    if filename.endswith('.tif'):
        tiff_path = os.path.join(input_dir, filename)
        png_path = os.path.join(output_dir, filename.replace('.tif', '.png'))

        with rasterio.open(tiff_path) as src:
            # Lire les bandes 1, 2, 3 (qui correspondent à B4(Rouge), B3(Vert), B2(Bleu) dans notre export)
            r = src.read(1)
            g = src.read(2)
            b = src.read(3)

            # Empiler pour créer une image HxWxC
            rgb = np.dstack((r, g, b))

            # Normalisation optique pour Sentinel-2 (Les valeurs typiques vont de 0 à 3000)
            # On coupe à 3000 pour éviter que les nuages ou toits très brillants n'assombrissent tout le reste
            rgb = np.clip(rgb, 0, 3000)

            # Conversion en 8 bits (0-255)
            rgb_8bit = (rgb / 3000.0 * 255.0).astype(np.uint8)

            # Sauvegarder en PNG
            Image.fromarray(rgb_8bit).save(png_path)

print("Conversion terminée ! Vous pouvez maintenant ouvrir le dossier IMAGES_POUR_LABELME dans LabelMe.")
