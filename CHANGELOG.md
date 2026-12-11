# Changelog

## Package v1.1.5

First combined package: Perforate Geometry Nodes **1.0.5** + Perforate Bridge **1.1.5**.

- Read the pattern directly from the node modifier and build a separate NURBS Proto CAD result.
- Preserve the editable source and let users return to it and rebake.
- Ask before converting over 500 cutters, with progress and cancellation during cutting.
- Improve crease shading in the quick view. Refine Viewport uses a faster mesh pass with a checked fallback; it never changes the CAD body.
- Include two demo panels and their STEP outputs: round through holes and square engraving.

## Geometry Nodes 1.0.5

- Reverse the diameter gradient; optionally vary engraving depth or emboss height across the pattern.
- Retain local-axis or surface-normal direction, built-in profiles, custom mesh cutters, preview, and surface selection masks.

