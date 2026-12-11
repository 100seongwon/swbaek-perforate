# Swbaek Perforate

**A Blender Geometry Nodes asset for live perforation, engraving, and embossing patterns. Optional: bake the same pattern to CAD with the independent bridge for NURBS Proto.**

[한국어 가이드](docs/README_KO.md) · [Examples](examples/) · [Changelog](CHANGELOG.md)

![Two Blender test panels: round through holes and square engraving](docs/media/perforate-workflow.png)

Lay out holes, recessed marks, and raised details directly on a product surface. Adjust the pattern in Blender first. If you need manufacturing geometry, bake the same pattern onto a NURBS Proto solid and export STEP. The bridge rebuilds supported cutters as CAD profiles; a 24-sided round preview does not become a 24-sided hole in STEP.

## What's included

| Component | Version | Use it for |
| --- | --- | --- |
| **Swbaek Perforate Geometry Nodes** | 1.0.5 | Live mesh patterns in Blender. No add-on needed. |
| **Swbaek Perforate Bridge** | 1.1.5 | Bake the node pattern onto a closed NURBS Proto solid. |
| **Two example panels** | Included | Round through holes and square engraving, plus sample STEP results. |

Tested with **Blender 5.3 on Windows**. The CAD bridge was tested with **[NURBS Proto 0.16.0](https://github.com/cekuhnen/blender-nurbs/releases/tag/v0.16.0)**, which you install separately. Other versions and platforms are not verified.

## Quick start: Geometry Nodes

1. Download `Swbaek_Perforate_Geometry_Nodes_1.0.5.blend` from [assets](assets/) or the release. Open it to try the panels, or use **File → Append → NodeTree → Swbaek Perforate 1.0.5** in your own file.
2. Add a Geometry Nodes modifier to a mesh and pick the appended group.
3. Set **Operation**, **Shape**, and **Pitch (mm)**. Under **Region | local XY**, set the pattern footprint and offsets. **Preview Only** shows the pattern without running the mesh Boolean.
4. Use the gradient controls for size or relief, and **Limit to Selection** to restrict where the pattern applies.

## Quick start: CAD and STEP

1. Enable NURBS Proto 0.16.0. In **Edit → Preferences → Get Extensions**, use the menu's **Install from Disk** to install `Swbaek_Perforate_Bridge_1.1.5.zip` from GitHub Releases. Do not unzip the install ZIP.
2. Open [Perforate_CAD_Demo.blend](examples/Perforate_CAD_Demo.blend) or add the same node group to your own **closed NURBS Proto CAD body**. A plain mesh or an open sheet cannot be baked by the bridge.
3. Select the source in Object Mode. Press **N → Perforate Bridge → Convert to NURBS**. It reads the node's cutter positions and settings and creates a separate CAD result. The original is kept.
4. Export the selected result using **NURBS Proto's STEP export**. Choose **Back to Geometry Nodes** to edit and rebake. Rebaking replaces the previous linked result, so export any earlier version you plan to keep.
5. If the solid looks rough in Blender, **Refine Viewport** regenerates only the display mesh. It does not change the B-rep or STEP. More than 500 cutters prompts for confirmation rather than truncating the pattern. Press **Esc** during cutting to cancel; an individual native calculation or final display build may briefly delay the response.

## Compatibility and scope

- **CAD profiles:** Round, Ellipse, Slot, Square, Hexagon, and Triangle. **Custom Cutter is mesh-only**, not supported by the CAD bridge.
- The node supports **Through Hole**, **Engrave**, and **Emboss**. Results depend on wall thickness, cut depth, and where the cutters intersect the solid. The bridge uses the node's placement on the display mesh, including sampled surface normals when selected; it does not fit a curve to arbitrary mesh detail.
- The CAD connector is coupled to NURBS Proto 0.16.0. It does not install or redistribute NURBS Proto or its CAD kernel.
- Large or complex results can take longer. The displayed mesh is an approximation; the example STEP files retain CAD bodies with circular or planar geometry.

## License

The source and original examples in this repository are provided under [GPL-3.0-or-later](LICENSE). NURBS Proto is a separate project by Claas Kuhnen. Swbaek Perforate is an independent project and is not affiliated with or endorsed by NURBS Proto or the Blender Foundation. No NURBS Proto binaries, CAD kernel, asset-library files, or third-party demo materials are bundled.

