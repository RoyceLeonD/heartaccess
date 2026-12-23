# How the atlas explains a result

Open **How Tos** for guided examples in **Guide**, or switch to **Methodology**, **Exports** or **Cite** in the same dialog. Each guided example restores the previous view on exit. Open **Trace the data** for the selected place or an information button for the relevant step. **Sources for this view** links the result to its evidence. Closing the explanation leaves the selected area intact.

## Motion and accessibility

The interaction follows the [Cinetic Studio v3 walkthrough guidance](https://github.com/Leonxlnx/cinetic/blob/3f7836b6b7b49f09c4b9768d8930b1ca8004164b/skills/cinetic-studio/references/directing.md). A fixed starting point connects the origin diagram to two modeled drives. Coverage then shows how many pairs support the median. The final step marks the selected measure on the map’s own scale.

The SVG drawings are original schematics. Counts and travel measures come from the selected summary row. Each step waits for input. The arrow keys move between steps and Escape closes the dialog. Reduced motion shows each diagram in its final state. The explanation runs without third-party scripts, media or audio.

A local 60 fps SVG timing study used the [Cinetic pace checker](https://github.com/Leonxlnx/cinetic/blob/3f7836b6b7b49f09c4b9768d8930b1ca8004164b/skills/cinetic-studio/scripts/tempo.py) to review the transition from origins to drives. The short pause after each drawing is intentional. Cinetic’s [MIT license](https://github.com/Leonxlnx/cinetic/blob/3f7836b6b7b49f09c4b9768d8930b1ca8004164b/LICENSE) covers its authoring tools.

## Verification

Run `node --test tests/guide.test.mjs` from the repository root. With Playwright Chromium installed, run `make build`, serve `build/site/` locally and run `node tests/smoke.mjs http://127.0.0.1:8000/`. The smoke test supplies synthetic summaries and map geometry for both supported manifest formats.

