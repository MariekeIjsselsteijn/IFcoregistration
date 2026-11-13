from czifile import CziFile
import tifffile
import numpy as np
import xml.etree.ElementTree as ET
from pathlib import Path

input_file = "/exports/path-demiranda/usr/Marieke/IFcoreg_testing/CycFC_STAR/input/tumor2_day2.czi"

# Read image and metadata
with CziFile(input_file) as czi:
    img = czi.asarray()
    metadata_xml = czi.metadata()

# Extract channel names
root = ET.fromstring(metadata_xml)

channel_names = []
for channel in root.findall(".//Channel"):
    name = channel.attrib.get("Name")
    if name:
        channel_names.append(name)

print("Channels:", channel_names)

# Define crops as (y1, y2, x1, x2)
crops = [
    (26000, 31000, 0, 5000),
    (19000, 24000, 10000, 15000),
    (22000, 27000, 29000, 34000)
]

base_name = Path(input_file).stem

for i, (y1, y2, x1, x2) in enumerate(crops, start=1):

    crop = img[:, :, :, y1:y2, x1:x2, :]
    crop = np.squeeze(crop)

    output_file = (
        f"/exports/path-demiranda/usr/Marieke/IFcoreg_testing/"
        f"CycFC_STAR/input/{base_name}_crop{i}.ome.tif"
    )

    tifffile.imwrite(
        output_file,
        crop,
        ome=True,
        metadata={
            "axes": "CYX",
            "Channel": {
                "Name": channel_names
            }
        }
    )

    print(f"Saved crop {i}: {output_file}")
    print(f"Shape: {crop.shape}")