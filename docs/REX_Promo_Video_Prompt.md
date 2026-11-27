# REX promotional video: shot list and generator prompt

Video generators can't browse a live site, so this has two parts: a shot list you record on the site, and a prompt that wraps those clips with generated intro, transitions, voiceover and outro.

---

## Part 1: Screen capture shot list (record at 1920×1080, light mode, browser zoom 110%)

[promo/record_shots.py](promo/record_shots.py) records these shots automatically, one clip per shot, in dist/promo_clips/ (run `python docs/promo/record_shots.py --help`). The web host rate-limits a scripted browser (429 Too Many Requests), so record from a local copy of dist/web-lite, the same build as the WordPress site: `--base http://127.0.0.1:8765/index.html`. To record by hand instead, start each clip from the Hub's Home page on the WordPress site. Move the cursor slowly and pause about 1.5 seconds after each click.

1. **Home:** the page loads, then a slow scroll over the catalogue counts.
2. **Capabilities:** open Capabilities, expand *Finance and Accounting*, and select *General Ledger*. Show the status pill and progress bar. Click a process in the register, and on the process page show the source citation line ("Source: … p. 83").
3. **Process page:** scroll the process map and pause on the legend. Click **Next ›** twice. Click a breadcrumb crumb to jump back up.
4. **Files:** on the same process page, scroll to **Files** and hover over Process map (BPMN), Process review, Standard operating procedures and Fit-gap workbook. The full site (dist/web) also lists Process flows (Visio) and the ArchiMate model.
5. **Map:** open Map and hold on the application overview graphic for 3 seconds. Click Oracle Fusion Cloud, then a pillar, then a module, then an area. Click the first crumb in the breadcrumb ("Map") to return.
6. **MDM:** open MDM, select *Composite records (360)*, then *Asset 360*. Show the columns and sample rows.
7. **Menu filtering:**
   - Open **Menu** (top left), choose Role → *Buyer*, then Application → *Oracle Fusion Cloud*.
   - Show the Pillar list shrinking to Oracle's pillars, then tick a pillar.
   - Show the count badge on the Menu button, then click **Clear all**.
8. **Project filter:** choose the project *Interim EAM–NetSuite integration* in the Menu. Show the breadcrumb starting with "Project: …" and the lists narrowing. Then open **Projects** and show the work items.
9. **Integrations:** open Integrations, select *Subledger close*, and show the line table, then the "Attested monthly by" link on a process.
10. **Legacy to new:** open a PeopleSoft HR process, such as *Hire a person*. Show the Legacy banner and the **Replaced by** table mapping each step to Oracle. This is the hero shot for the transformation story, so hold on the table for 3 seconds. Then click through to the Oracle process it maps to, so the editor has both ends for a split screen.
11. **Raise a request:** on a process page, click *Raise a request*, choose *Service request*, category *Access*, application *Microsoft Fabric* and a role, fill in the short description and business need, click *Create sample ticket* and show the licence check line.
12. **Glossary:** open Glossary, type "payroll" in the filter, and show the results narrowing.
13. **Why page:** a slow scroll over the use-case cards and the proof-of-concept panel.
14. **AI Enabled, start in the ITSM (new department):** open AI Enabled, keep *Start in the ITSM* selected and click **Play**. Let it run all 21 steps (about 75 seconds): the requester asks the ITSM for a new department, the ITSM asks the Business Process Hub which process applies, confirms it with the requester, collects the answers, and coordinates Purview, Azure DevOps and Oracle Fusion Cloud through Test and Production until the Hub is updated. Keep the *Agent tasks* board in frame, and hold on the steps marked *Human decision* (the requester confirms, the data owners approve, the change manager releases, the requester accepts). The editor speeds the middle steps up; steps 1 to 6 and the last step play at normal speed.

---

## Part 2: Prompt for the video generator

> Create a 90–105 second promotional video for **REX, The Retrieval EXpert**, the discovery engine behind the **Business Process Hub**.
>
> **The core message: REX helps an organization achieve a real transformation, not just a system replacement.** Too many programs install new software and keep the old way of working. REX shows how the business works today, how it should work tomorrow, and the step-by-step path between the two. Every section of the video should move along that arc: today → target → the path → a business that has really changed. Tagline, used once at the close: **"Make REX your retriever."**
>
> Tone: confident, calm and enterprise, not hype. Visual style: clean, light backgrounds, deep navy (#0b3a5b) with a single blue accent (#2563eb), subtle motion graphics, no stock footage of people in offices. I will supply 14 screen-capture clips; place them inside a floating, softly shadowed browser frame with gentle zoom-and-pan. Add short on-screen captions (max 6 words) to each clip.
>
> **Structure and voiceover:**
>
> 1. *(0–8s, generated)* **Today.** A tangle of aging screens, spreadsheets and paper procedures, slightly desaturated. A new system drops in on top, but the tangle stays underneath. VO: "Most transformations replace the software and keep the old way of working. The business never really changes."
> 2. *(8–14s, generated)* The tangle unravels and reorganizes into one clear tree of processes, in full colour. Title card "REX: The Retrieval EXpert", subtitle "From how you work today to how you should work tomorrow." VO: "REX builds the map a real transformation needs, drawn from the software manufacturers' own documentation."
> 3. *(14–24s, clips 1–2)* Caption: "Start from the business." VO: "Start from what the business does: finance, procurement, people, assets. Not from the technology."
> 4. *(24–34s, clips 3–4)* Caption: "See the target, step by step." VO: "Every process shows the new way of working: each step, who does it, and a citation to the manufacturer's guide. Take it straight into design as BPMN, Visio, a fit-gap workbook or an ArchiMate model."
> 5. *(34–42s, clip 5)* Caption: "Transform the whole landscape." VO: "The Map shows the whole application landscape and how it connects, so change is planned across the business, not one system at a time."
> 6. *(42–48s, clip 6)* Caption: "Clean data, defined once." VO: "Transformations stall on bad data. Master data tables define the golden records every new process depends on."
> 7. *(48–58s, clips 7–8)* Caption: "Know what changes, for whom." VO: "Filter by role or by project to see exactly what changes for each person, and what each project delivers."
> 8. *(58–68s, clips 9–11)* **The turning point.** Caption: "From legacy to new, step by step." On clip 10, split the frame: the legacy process on the left, its new process on the right, with lines drawing between matching steps. VO: "Every legacy process maps step by step to the process that replaces it, so nothing the business relies on is lost. Controls are built into the new way of working from day one: attested integrations and licence-checked access."
> 9. *(68–83s, clip 14)* **Ask once.** Caption: "Humans approve. AI orchestrates." Show the hub and spoke diagram with the ITSM at the centre; let steps 1 to 6 play at normal speed, then speed through the approval, Test and release, and slow down for the last step, the Hub updated. VO: "Next, you won't even need to know where to start. Ask the service desk for a new department. It asks the Hub which business process applies, checks with you, and asks only what that process needs. Then it coordinates each application's AI agent through Test and Production, and keeps track of every one of them. People make every decision: the data owners approve, the change manager releases, and you accept. Humans approve. AI orchestrates. And the Hub is updated, so the next request starts from the truth."
> 10. *(83–91s, clips 12–13)* Caption: "Evidence, not assumptions." VO: "Everything is drafted from the software manufacturers' published information. It's a proof of concept, ready to be shaped around your own designs, your ticketing system and your project portfolio."
> 11. *(91–100s, generated)* **Tomorrow.** The opening tangle returns for a moment, then dissolves. In its place, the clear process tree lights up and resolves into the REX logo. Text: "REX: real transformation, built on evidence." VO: "Don't just change systems. Change how the business works." Final beat: the tagline **"Make REX your retriever."** appears under the logo, and the VO says it with a slight smile.
>
> **Audio:** a minimal electronic bed at about 90 BPM, muted and slightly dissonant in section 1, opening up in section 2 and rising at section 8 and carrying through section 9. Narrator: warm, mid-range, neutral accent.
>
> **On-screen disclaimer** (last 4 seconds, small text): "Proof of concept. Process content drafted from software manufacturers' published documentation; not a client configuration."
>
> **Do not:** show or invent any company, city or client names; show real personal data; use the word "municipal".

---

## Other features worth showing

- **Tiles view:** the List/Tiles switch on Business Processes, drilling down by tiles.
- **Test scripts:** the draft test scripts generated from a process's steps.
- **Training:** training material by capability and role, and the "Training" marker on steps.
- **Roles page:** "Buyer (Oracle)" with its processes, procedures and test scripts.
- **Export Markdown:** one click turns a process into a file an AI assistant can load as a prompt, which suits the "AI-ready" message.
- **Hand-over links:** clicking a hand-over box in a process map, such as ITSM-SVM-REQ-01 → REQ-04, to show processes linking across applications.
- **Dark mode toggle:** a quick two-second flourish.
- **Easter egg:** end on the 👋 in the corner of the About page opening the "REX says hi" video as a post-credits moment, right after "Make REX your retriever."
