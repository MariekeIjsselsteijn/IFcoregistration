#dependencies
from aicsimageio.readers import CziReader
from aicsimageio import AICSImage
import tifffile
from pathlib import Path
import numpy as np
import argparse
from src.coreg_functions import register_dapi, export_qc_metrics, transform_and_stack, round2_transform, save_pyramidal_ometiff, load_image
import psutil
import os
import time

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

    print("Before")
    mem = psutil.Process(os.getpid()).memory_info().rss / 1024**3
    print(f"Memory usage: {mem:.2f} GB")

    t0=time.time()

    r1, channel_names1 = load_image(r1_file)
    r2, channel_names2 = load_image(r2_file)

    print(r1.shape)
    print(channel_names1)

    print(r2.shape)
    print(channel_names2)

    dapi1 = r1[0]
    dapi2 = r2[0]

    dapi1_small = dapi1[::16, ::16].compute()
    dapi2_small = dapi2[::16, ::16].compute()

    print("Loaded images")

    print("Loaded images")
    mem = psutil.Process(os.getpid()).memory_info().rss / 1024**3
    print(f"Memory usage: {mem:.2f} GB")

    print(f"Loading took {(time.time() - t0):.1f} seconds")

    #Transformation
    transform = register_dapi(
        dapi1_small,
        dapi2_small,
        downsample_factor=16,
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
    ref_y, ref_x = dapi1.shape

    n_channels = (
        r1.shape[0]
        + r2.shape[0]
    )

    tmp_file = output_folder / f"{sample_id}_tmp_memmap.dat"

    final_stack = np.memmap(
        tmp_file,
        dtype=np.uint16,
        mode="w+",
        shape=(n_channels, ref_y, ref_x),
    )

    final_stack = transform_and_stack(
        r1=r1,
        r2=r2,
        transform=transform["transform"],
        reference_shape=dapi1.shape,
        final_stack=final_stack,
    )
    
    print("Files merged")

    channel_names = [
        f"{name}_R1"
        for name in channel_names1
    ]

    channel_names.extend(
        [
            f"{name}_R2"
            for name in channel_names2
        ]
    )

    print("Channel names:", channel_names)
    print("Final stack shape:", final_stack.shape)
    print("Number of channel names:", len(channel_names))

    save_pyramidal_ometiff(
        output_folder / f"{sample_id}_registered_pyramidal.ome.tif",
        final_stack,
        channel_names
    )



r1_files = []

r1_files.extend(
    input_folder.glob("*_r1.czi")
)

r1_files.extend(
    input_folder.glob("*_r1.ome.tif")
)

r1_files.extend(
    input_folder.glob("*_r1.ome.tiff")
)

print(f"Found {len(r1_files)} R1 file(s) in {input_folder}")

for r1_file in r1_files:

    if r1_file.suffix.lower() == ".czi":

        sample_id = r1_file.stem.replace("_r1", "")
        r2_file = input_folder / f"{sample_id}_r2.czi"

    elif r1_file.name.endswith(".ome.tif"):

        sample_id = r1_file.name.replace(
            "_r1.ome.tif",
            ""
        )

        r2_file = input_folder / (
            f"{sample_id}_r2.ome.tif"
        )

    elif r1_file.name.endswith(".ome.tiff"):

        sample_id = r1_file.name.replace(
            "_r1.ome.tiff",
            ""
        )

        r2_file = input_folder / (
            f"{sample_id}_r2.ome.tiff"
        )

    process_sample(
        sample_id,
        r1_file,
        r2_file,
        output_folder
    )
