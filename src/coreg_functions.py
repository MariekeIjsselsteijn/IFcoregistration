from aicsimageio.readers import CziReader
from aicsimageio import AICSImage
import SimpleITK as sitk
import tifffile
from pathlib import Path
import matplotlib.pyplot as plt
import pandas as pd
from skimage.registration import phase_cross_correlation
from skimage.transform import downscale_local_mean, resize
import numpy as np
import psutil
import os
import time

def load_image(image_file):
    suffixes = [s.lower() for s in image_file.suffixes]

    # CZI
    if image_file.suffix.lower() == ".czi":
        img = CziReader(image_file)
        data = img.mosaic_dask_data

        # convert to CYX if needed
        if len(data.shape) == 4:
            # MCYX -> CYX
            data = data[0]

        channel_names = list(img.channel_names)
        return data, channel_names

    # OME-TIFF
    elif suffixes[-2:] == [".ome", ".tif"] or suffixes[-2:] == [".ome", ".tiff"]:
        img = AICSImage(image_file)
        data = img.get_image_dask_data("CYX")
        channel_names = list(img.channel_names)
        return data, channel_names

    else:
        raise ValueError(f"Unsupported image type: {image_file}")

def register_dapi(
    fixed_small,
    moving_small,
    downsample_factor=8,
    rigid_refinement=True,
):

    h = min(fixed_small.shape[0], moving_small.shape[0])
    w = min(fixed_small.shape[1], moving_small.shape[1])

    fixed_small = fixed_small[:h, :w]
    moving_small = moving_small[:h, :w]

    #estimate xyshift
    estimated_shift, _, _ = phase_cross_correlation(
        fixed_small,
        moving_small,
        upsample_factor=10,
    )

    tx = float(estimated_shift[1])
    ty = float(estimated_shift[0])

    #no refinement needed (rigid_refinement=FALSE)
    if not rigid_refinement:

        full_transform = sitk.TranslationTransform(2)

        full_transform.SetOffset(
            (
                tx * downsample_factor,
                ty * downsample_factor,
            )
        )

        return full_transform

    #ITK refinement
    fixed_itk = sitk.GetImageFromArray(
        fixed_small.astype(np.float32)
    )

    moving_itk = sitk.GetImageFromArray(
        moving_small.astype(np.float32)
    )

    initial_transform = sitk.TranslationTransform(2)

    initial_transform.SetOffset(
        (
            -tx,
            -ty,
        )
    )

    registration = sitk.ImageRegistrationMethod()

    registration.SetMetricAsMattesMutualInformation(
        numberOfHistogramBins=50
    )

    registration.SetMetricSamplingStrategy(
        registration.RANDOM
    )

    registration.SetMetricSamplingPercentage(
        0.1
    )

    registration.SetInterpolator(
        sitk.sitkLinear
    )

    registration.SetOptimizerAsRegularStepGradientDescent(
        learningRate=1.0,
        minStep=1e-4,
        numberOfIterations=300,
    )

    registration.SetShrinkFactorsPerLevel(
        [4, 2, 1]
    )

    registration.SetSmoothingSigmasPerLevel(
        [2, 1, 0]
    )

    registration.SetInitialTransform(
        initial_transform,
        inPlace=False,
    )

    final_transform_small = registration.Execute(
        fixed_itk,
        moving_itk,
    )

    # extract refined translation
    trans_x, trans_y = final_transform_small.GetParameters()

    # scale back to full resolution
    full_transform = sitk.TranslationTransform(2)

    full_transform.SetOffset(
        (
            trans_x * downsample_factor,
            trans_y * downsample_factor,
        )
    )

    qc_transform = sitk.TranslationTransform(2)

    qc_transform.SetOffset(
        (
            trans_x,
            trans_y,
        )
    )

    registered_small = sitk.GetArrayFromImage(
        sitk.Resample(
            moving_itk,
            fixed_itk,
            qc_transform,
            sitk.sitkLinear,
            0.0
        )
    )

    return {
        "transform": full_transform,
        "fixed_small": fixed_small,
        "moving_small": moving_small,
        "registered_small": registered_small,
        "shift_x": trans_x,
        "shift_y": trans_y,
}

def export_qc_metrics(
    sample_id,
    dapi1_small,
    dapi2_small,
    registered_small,
    metrics,
    output_dir,
    zoom_size=500,
):

    output_dir = Path(output_dir)
    output_dir.mkdir(exist_ok=True, parents=True)

    # ---------------------------------------------------------
    # Helper
    # ---------------------------------------------------------

    def make_overlay(img1, img2):

        overlay = np.zeros(
            (*img1.shape, 3),
            dtype=np.float32
        )

        overlay[..., 0] = (
            img1 /
            np.percentile(img1, 99.5)
        )

        overlay[..., 1] = (
            img2 /
            np.percentile(img2, 99.5)
        )

        return np.clip(overlay, 0, 1)

    # ---------------------------------------------------------
    # Before registration
    # ---------------------------------------------------------

    overlay_before = make_overlay(
        dapi1_small,
        dapi2_small
    )

    plt.figure(figsize=(12, 12))
    plt.imshow(overlay_before)
    plt.axis("off")
    plt.tight_layout()

    plt.savefig(
        output_dir /
        f"{sample_id}_before_registration.png",
        dpi=200,
        bbox_inches="tight"
    )

    plt.close()

    # ---------------------------------------------------------
    # After registration
    # ---------------------------------------------------------

    overlay_after = make_overlay(
        dapi1_small,
        registered_small
    )

    plt.figure(figsize=(12, 12))
    plt.imshow(overlay_after)
    plt.axis("off")
    plt.tight_layout()

    plt.savefig(
        output_dir /
        f"{sample_id}_after_registration.png",
        dpi=200,
        bbox_inches="tight"
    )

    plt.close()

    # ---------------------------------------------------------
    # Zoom crop
    # ---------------------------------------------------------

    h, w = dapi1_small.shape

    cy = h // 2
    cx = w // 2

    half = zoom_size // 2

    y1 = max(0, cy - half)
    y2 = min(h, cy + half)

    x1 = max(0, cx - half)
    x2 = min(w, cx + half)

    zoom_overlay = overlay_after[
        y1:y2,
        x1:x2
    ]

    plt.figure(figsize=(8, 8))
    plt.imshow(zoom_overlay)
    plt.axis("off")
    plt.tight_layout()

    plt.savefig(
        output_dir /
        f"{sample_id}_zoom_registration.png",
        dpi=300,
        bbox_inches="tight"
    )

    plt.close()

    # ---------------------------------------------------------
    # CSV
    # ---------------------------------------------------------

    metrics_csv = output_dir / "registration_metrics.csv"

    row = pd.DataFrame([metrics])

    if metrics_csv.exists():

        old = pd.read_csv(metrics_csv)

        pd.concat(
            [old, row],
            ignore_index=True
        ).to_csv(
            metrics_csv,
            index=False
        )

    else:

        row.to_csv(
            metrics_csv,
            index=False
        )

def round2_transform(
    round2_data,
    reference_shape,
    transform,
):

    ref_y, ref_x = reference_shape

    fixed_reference = sitk.Image(
        int(ref_x),
        int(ref_y),
        sitk.sitkFloat32
    )

    for c in range(round2_data.shape[0]):

        print(f"Loading R2 channel {c+1}/{round2_data.shape[0]}")

        moving_channel = sitk.GetImageFromArray(
            round2_data[c]
            .compute()
            .astype(np.float32)
        )

        registered = sitk.Resample(
            moving_channel,
            fixed_reference,
            transform,
            sitk.sitkLinear,
            0.0
        )

        yield sitk.GetArrayFromImage(
            registered
        ).astype(np.uint16)


def transform_and_stack(
    r1,
    r2,
    transform,
    reference_shape,
    final_stack,
):

    # R1 channels
    for c in range(r1.shape[0]):

        final_stack[c] = (
            r1[c]
            .compute()
            .astype(np.uint16, copy=False)
        )

        print(f"Stacked R1 channel {c+1}/{r1.shape[0]}")
        mem = psutil.Process(os.getpid()).memory_info().rss / 1024**3
        print(f"RAM: {mem:.2f} GB")

    # R2 channels
    offset = r1.shape[0]

    for c, registered_channel in enumerate(
        round2_transform(
            round2_data=r2,
            reference_shape=reference_shape,
            transform=transform,
        )
    ):

        final_stack[offset + c] = registered_channel

        print(f"Stacked R2 channel {c+1}/{r2.shape[0]}")
        mem = psutil.Process(os.getpid()).memory_info().rss / 1024**3
        print(f"RAM: {mem:.2f} GB")

    final_stack.flush()

    return final_stack

def save_pyramidal_ometiff(
    output_file,
    stack,
    channel_names,
    tile_size=512,
):

    stack = stack.astype(np.uint16, copy=False)

    current = stack

    n_levels = 1
    tmp = current

    while min(tmp.shape[-2:]) > 1024:

        tmp = downscale_local_mean(
            tmp,
            (1, 2, 2)
        )

        n_levels += 1

    print(f"Writing {n_levels} pyramid levels")

    mem = psutil.Process(os.getpid()).memory_info().rss / 1024**3
    print(f"RAM before writing: {mem:.2f} GB")

    with tifffile.TiffWriter(
        output_file,
        bigtiff=True
    ) as tif:

        # Full resolution level
        tif.write(
            current,
            subifds=n_levels - 1,
            tile=(tile_size, tile_size),
            compression="zlib",
            predictor=True,
            metadata={
                "axes": "CYX",
                "Channel": {
                    "Name": channel_names
                }
            }
        )

        level = 1

        while min(current.shape[-2:]) > 1024:

            mem = psutil.Process(os.getpid()).memory_info().rss / 1024**3
            print(f"Before level {level}: {mem:.2f} GB")

            current = downscale_local_mean(
                current,
                (1, 2, 2)
            )

            current = current.astype(
                np.uint16,
                copy=False
            )

            mem = psutil.Process(os.getpid()).memory_info().rss / 1024**3
            print(f"After level {level}: {mem:.2f} GB")

            print(
                f"Writing level {level}: "
                f"{current.shape}"
            )

            tif.write(
                current,
                tile=(tile_size, tile_size),
                compression="zlib",
                predictor=True,
                subfiletype=1
            )

            level += 1