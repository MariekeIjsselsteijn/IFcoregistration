# IF Coregistration tool

Pipeline for co-registering multiplex IF rounds. The coregistration is performed on the two DAPI images and relies on xy shift by the SimpleITK python package (1).
The defined shift is then applied to all channels in the CZI images after which both rounds are merged and exported as pyramidal ome.tiff files. 

## Input

Folder containing the r1 and r2 czi files for the different samples to coregister:
- Sample1_r1.czi
- Sample1_r2.czi
  
- Sample2_r1.czi
- Sample2_r2.czi

## Output

- Sample1_registered_pyramidal.ome.tiff
- Sample2_registered_pyramidal.ome.tiff

## Use 
```
python coregistration.py --input /path/to/inputfolder --output /path/to/outputfolder
```

## Reference
(1) B. C. Lowekamp, D. T. Chen, L. Ibáñez, D. Blezek, “The Design of SimpleITK”, Front. Neuroinform., 7:45. doi: 10.3389/fninf.2013.00045, 2013
``
