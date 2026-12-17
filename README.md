# Morocco Sentinel-2 LULC: reference masks, spatial folds and code

Data and code for the article:

> J. Abrouch, R. Korchiyne and Z. Aafir, "Spatially Robust Benchmarking of Deep Semantic Segmentation and Spectral Band Selection for Land Use and Land Cover Mapping in Morocco With Sentinel-2," submitted to *IEEE Journal of Selected Topics in Applied Earth Observations and Remote Sensing*.

The dataset contains 60 Sentinel-2 scenes of 20.48 × 20.48 km in Morocco (six sampling strata × 10 points), labelled by hand into six land use and land cover classes, with the spatial cross-validation folds used in the article and a second, independent annotation of six scenes.

## Contents

```
data/
  scenes.csv                 one row per scene: stratum, point, longitude/latitude of the centre (WGS84),
                             size in pixels, number of polygons, fold, spatial group, inter-annotator flag,
                             class percentages
  classes.csv                pixel value, class name and display colour
  folds.json                 fold and spatial group of every scene, overlapping scene pairs (5 folds, seed 42)
  masks/                     60 reference masks (PNG, uint8, values 0-6), same grid as the composites
  annotations/annotator1/    60 LabelMe polygon files of the reference annotation
  annotations/annotator2/    6 LabelMe polygon files of the second, independent annotation
  masks_annotator2/          the 6 second-annotation masks, rasterised as the reference masks
code/
  gee/                       Google Earth Engine export scripts and the 8-bit rendering used for annotation
  PREPROCESSING_patches.ipynb   extraction of 512 x 512 patches (stride 256) from the composites
  FUSION_BANDES_LULC.ipynb      addition of the red-edge and SWIR bands to the patches
  ETUDE_COMPARATIVE_LULC.ipynb  spatial folds, benchmark, spectral ablation, statistics,
                                comparison with WorldCover / Dynamic World, inter-annotator agreement
  VERIF_QA60.ipynb              check of the QA60 cloud mask on the 2024 collection
  iaa_agreement.py              stand-alone computation of the inter-annotator agreement
```

The Sentinel-2 composites themselves (GeoTIFF, about 9 GB) are distributed in the Zenodo record only, not in the GitHub repository.

## Classes

| Value | Class | Colour (RGB) |
|---|---|---|
| 0 | nodata (ignored in training and evaluation) | 0, 0, 0 |
| 1 | water | 30, 110, 220 |
| 2 | urban | 220, 40, 40 |
| 3 | agriculture | 140, 220, 90 |
| 4 | forest | 20, 110, 40 |
| 5 | rangeland | 200, 190, 110 |
| 6 | barren | 240, 220, 170 |

The class definitions and annotation rules are given in Appendix A of the article.

## Imagery

* Collection `COPERNICUS/S2_SR_HARMONIZED`, 1 January to 30 December 2024 (`filterDate('2024-01-01', '2024-12-31')`), scenes with `CLOUDY_PIXEL_PERCENTAGE < 20`, QA60 cloud and cirrus bits masked, per-pixel median.
* Grid: EPSG:3857, 10 m Mercator pixels (8.1 to 9.2 m on the ground), square of 20.48 km around each point; scenes measure 2 227 to 2 530 pixels per side.
* Export v1: B4, B3, B2, B8 (reflectance × 10 000, float32) and NDVI.
* Export v2: B4, B8, B5, B6, B7, B8A, B11, B12 (uint16). B4 and B8 are control bands; the 20 m bands were resampled by Earth Engine with its default nearest-neighbour method.
* Annotation images: 8-bit true colour (B4-B3-B2), linear stretch of reflectance 0 to 0.3.

The scene names keep the French names of the sampling strata (`Urbain_Dense`, `Agriculture_Irriguee`, `Foret_et_Montagne`, `Desert_et_Sol_Nu`, `Zones_Humides_Eau`, `Littoral_et_Ports`). A stratum describes the landscape intended around the sampling point, not the content of every scene: for example `Littoral_et_Ports_P01` is entirely open sea and `Zones_Humides_Eau_P09` is a dry mountain area.

## Annotation files

The LabelMe files are those used to produce the masks, with the embedded image removed (`imageData` set to `null`) and `imagePath` reduced to the file name. Rasterising the polygons in file order with `cv2.fillPoly` (the last polygon wins) and the class values above reproduces every mask in `data/masks/` exactly. Labels are case-insensitive (one file of the second annotation uses `Barren`).

To recompute the inter-annotator agreement:

```
python code/iaa_agreement.py data/annotations/annotator1 data/annotations/annotator2 out
```

Add the folder of the 8-bit PNG renderings as a fourth argument to also draw the map figure.

## Running the notebooks

The notebooks were run in Google Colab and expect the folders of the original Google Drive (`DATASET_PHD_MAROC_2048`, `DATASET_PHD_MAROC_2048_EXT`, `DATASET_PHD_MAROC_2048_REF`); the paths are set in the `CFG` class at the top of each notebook. Comments in the notebooks are in French. Replace `YOUR_GEE_PROJECT` with your own Earth Engine project. The order is: `code/gee` exports, `PREPROCESSING_patches.ipynb`, `FUSION_BANDES_LULC.ipynb`, then `ETUDE_COMPARATIVE_LULC.ipynb`, which reloads the folds from `folds.json`.

## Licences

* Data (`data/` and the Sentinel-2 composites): [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), see `LICENSE-DATA.md`. The composites contain modified Copernicus Sentinel data (2024).
* Code (`code/`): MIT, see `LICENSE`.

## Citation

Please cite the article and the Zenodo record (see `CITATION.cff`).
