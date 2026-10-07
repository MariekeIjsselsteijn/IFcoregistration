#dependencies
from aicsimageio.readers import CziReader
import tifffile
from pathlib import Path
import numpy as np
from src.coreg_functions import register_dapi, export_qc_metrics, round2_transform, save_pyramidal_ometiff

#variables
input_folder = Path("/exports/path-demiranda/usr/Marieke/IFcoregistration/input")
output_folder = Path("/exports/path-demiranda/usr/Marieke/IFcoregistration/output")


#Image loading
img1 = CziReader(input_folder/"round1.czi")
img2 = CziReader(input_folder/"round2.czi")

r1 = img1.mosaic_data
r2 = img2.mosaic_data

dapi1 = r1[0,0]
dapi2 = r2[0,0]


#Transformation
transform = register_dapi(
    dapi1,
    dapi2,
    downsample_factor=8,
    rigid_refinement=True
)

print("Transformation complete")
#QC metrics
sample_id = "test_img1"

export_qc_metrics(
    sample_id=sample_id,
    dapi1_small=transform["fixed_small"],
    dapi2_small=transform["moving_small"],
    registered_small=transform["registered_small"],
    metrics={
        "sample_id": sample_id,
        "shift_x": transform["shift_x"],
        "shift_y": transform["shift_y"]
    },
    output_dir= output_folder / "QC"
)

print("QC metrics exported")

#transformation of round2 channels
transform_val = transform["transform"]

registered_r2 = round2_transform(
    round2_data=r2,
    reference_shape=dapi1.shape,
    transform=transform_val
)


#Merging of rounds
final_stack = np.stack([
    r1[0, 0],
    r1[0, 1],
    r1[0, 2],
    registered_r2[0],
    registered_r2[1],
    registered_r2[2],
])

print("Files merged")

#Writing final tiff
final_stack = final_stack.astype(np.uint16, copy=False)

channel_names = [
    "DAPI_R1",
    "AF488_R1",
    "AF647_R1",
    "DAPI_R2",
    "AF488_R2",
    "AF647_R2",
]

save_pyramidal_ometiff(
    output_folder / f"{sample_id}_registered_pyramidal.ome.tif",
    final_stack,
    channel_names
)