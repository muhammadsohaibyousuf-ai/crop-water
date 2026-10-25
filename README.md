# Crop-water balance

A small, dependency-free Python model that tracks daily root-zone soil water,
crop evapotranspiration, stress, drainage, and irrigation recommendations.

## Run

Python 3.10 or newer is required. From this folder:

```powershell
python crop_water.py example_weather.csv --taw 120 --depletion-fraction 0.5
```

Daily results are written as CSV to standard output, followed by a seasonal
summary. Save the results to a file with `-o results.csv`.

The input CSV needs these columns:

| Column | Meaning | Unit |
| --- | --- | --- |
| `date` | Day label | — |
| `rain_mm` | Daily rainfall | mm |
| `et0_mm` | Reference evapotranspiration | mm/day |
| `kc` | Crop coefficient | — |

`--taw` is the root-zone total available water in millimetres. The initial
soil water defaults to field capacity and can be changed with
`--initial-water-fraction` (a value from 0 to 1). Irrigation is recommended
when root-zone depletion exceeds `--depletion-fraction` of TAW; the model
refills the bucket to field capacity. Actual crop ET is reduced according to
the FAO-style depletion stress coefficient. Water above TAW is counted as
drainage.

This is an educational daily bucket model, not a calibrated field-management
tool. It does not model runoff, changing root depth, or soil layers.

## Test

```powershell
python -m unittest
```
