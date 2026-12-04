# V2 verification

- Microsoft Edge opened the offline HTML and rendered the 3D BIM chart. The graph responded to a drag and the V1 → V3 selector displayed the expected 30 additions and retained slab role change. A browser screenshot of the rendered chart was captured in the session.
- The remaining browser interactions were interrupted when the Windows browser-control connection could no longer verify the active URL. Interactive click selection, the combined filter sequence, and the WebGL-disabled run were therefore checked through the application with test inputs and a chart recorder. Those checks do not represent a full browser pass or screenshot set.
- The application checks also verified both revision breakdowns, the architecture label, the side-by-side estimator table, the default 2D fit, Madrid and UTC labels with identical timeline coordinates, and a single-view module mount.
- All 155 previous evidence hashes matched. V2 additionally fingerprints the saved revision register. No fit or scheduling solver was executed.
