# Course requirements and remaining work

Read from Canvas on November 9, 2026. The repository uses the instructor's
November 5 proposal feedback: compare same-hour-last-week, OLS, and PJM on 2024,
use whole-day/week paired bootstrap intervals, and keep 2025 untouched.

## Baseline checkpoint — November 9, 11:59 PM Eastern

Required baseline.txt under 500 words with the exact nine ## headings in the
assignment; optional baseline.png. Use first names only, no Penn IDs or email
addresses. The Canvas group is coolmathkids; the user confirmed Dwight, Reider,
and Veda. The assignment says the member whose surname comes first
alphabetically uploads for the group: Dwight. Files are prepared locally;
preparing them does not submit the assignment.

https://canvas.upenn.edu/courses/1949157/assignments/15223166

## Early paper draft — November 16, 11:59 PM Eastern

A feasibility checkpoint: acquired/loaded data with size and shape, one baseline
result, and a section-by-section paper outline. See submission/early_draft.txt.
Before this milestone, the proposed division is Reider on data/reproduction,
Dwight on ridge/lasso, Veda on outline/limitations; all members review the work.
This is a proposed future division, not a claim of completed contributions.

https://canvas.upenn.edu/courses/1949157/assignments/15115314

## Final analysis and deliverables

- November 30: analysis complete.
- December 4: paper/video draft.
- December 11, 11:59 PM Eastern: final paper and five-minute video.

The paper uses official NeurIPS LaTeX style, at most six main-text pages plus
references/appendices. Include abstract, introduction/motivation, related work,
method, baseline comparisons, results, and limitations. Negative results are
acceptable. State contributions truthfully and include a one- or two-sentence
AI-use statement in acknowledgements. Every member speaks in the video, and
five minutes is a hard limit. Submit the paper PDF and a hosted video link.
Do not describe the course's proposed proceedings as peer reviewed.

https://canvas.upenn.edu/courses/1949157/assignments/15115300

## Before opening 2025

1. Reproduce the baseline and review its cleaning and lag conventions.
2. Add ridge/lasso on the same features; choose penalties with forward folds.
3. If useful, add a small tree/boosting comparison using the same budget and
   availability rules. Do all feature/parameter choices using pre-2025 data.
4. Inspect 2024 error by hour, month, weekday/holiday and available peak-demand
   hours; distinguish exploration from predeclared final comparisons.
5. Freeze preprocessing, model family/grid choices, retraining policy, common
   evaluation mask, metrics, bootstrap settings, and figure specifications.
6. Save the frozen configuration and its hash before downloading 2025; score
   the fixed pipeline once and preserve that result. Report any unavoidable
   post-test change explicitly rather than quietly retuning.
7. Each member independently reruns the code and checks cited sources, then
   revise the AI-use statement to reflect what members actually verified.
