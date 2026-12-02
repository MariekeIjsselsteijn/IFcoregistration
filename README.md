# IF Coregistration pipeline

Pipeline for co-registering multiplex IF rounds. The coregistration is performed on the two DAPI images and relies on xy shift by the SimpleITK python package (1).
The defined shift is then applied to all channels in the images after which both rounds are merged and exported as pyramidal ome.tiff files.

## Installation
Create the environment using the environment.yml file:
```
conda env create --file environment.yml
```

## Requirements
~32gb RAM for ROI coregistration

~100gb RAM for whole slide scans 

## Input
The pipeline can be directly applied to either .czi or .ome.tiff files. The method is applicable to full slide scans or ROIs, but full slide scans can quickly become over 100gb during coregistration, and due to their size can be more  difficult to coregister. Therefore, using ROIs is recommended. 

### Data structure:
Folder containing the r1 and r2 files for the different samples to coregister:

- Sample1_r1.czi or Sample1_r1.ome.tiff
- Sample1_r2.czi or Sample1_r2.ome.tiff
- 
- Sample2_r1.czi or Sample2_r1.ome.tiff
- Sample2_r2.czi or Sample2_r2.ome.tiff

## Usage 
```
python coregistration.py --input /path/to/inputfolder --output /path/to/outputfolder
```

## Output

- Sample1_registered_pyramidal.ome.tiff
- Sample2_registered_pyramidal.ome.tiff
- QC:
    - 



## Extra tools
tools/Imagecrop_czi.py: script to export ROIs from large full-slide .czi scans  

## Reference
(1) B. C. Lowekamp, D. T. Chen, L. Ibáñez, D. Blezek, “The Design of SimpleITK”, Front. Neuroinform., 7:45. doi: 10.3389/fninf.2013.00045, 2013
``
