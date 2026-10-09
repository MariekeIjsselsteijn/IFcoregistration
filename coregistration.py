#dependencies
from aicsimageio.readers import CziReader
import tifffile
from pathlib import Path
import numpy as np
import argparse
from src.coreg_functions import register_dapi, export_qc_metrics, round2_transform, save_pyramidal_ometiff


#Argument definition
parser = argparse.ArgumentParser()
parser.add_argument(
    "--input",
    required=True
)

parser.add_argument(
    "--output",
    required=True
)

args = parser.parse_args()

input_folder = Path(args.input)
output_folder = Path(args.output)


def process_sample(
    sample_id,
    r1_file,
    r2_file,
    output_folder,
):
    #Image loading
    print(f"processing {sample_id}")

    img1 = CziReader(r1_file)
    img2 = CziReader(r2_file)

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
    r1_channels = [
        r1[0, c]
        for c in range(r1.shape[1])
    ]

    r2_channels = [
        registered_r2[c]
        for c in range(registered_r2.shape[0])
    ]

    final_stack = np.stack(
        r1_channels + r2_channels
    )

    channel_names = [
        f"{name}_R1"
        for name in img1.channel_names
    ]

    channel_names.extend(
        [
            f"{name}_R2"
            for name in img2.channel_names
        ]
    )

    print("Files merged")

    #Writing final tiff
    final_stack = final_stack.astype(np.uint16, copy=False)

    save_pyramidal_ometiff(
        output_folder / f"{sample_id}_registered_pyramidal.ome.tif",
        final_stack,
        channel_names
    )



for r1_file in input_folder.glob("*_r1.czi"):

    sample_id = r1_file.stem.replace("_r1", "")

    r2_file = input_folder / f"{sample_id}_r2.czi"

    process_sample(
        sample_id,
        r1_file,
        r2_file,
        output_folder
    )