"""Build the NeurIPS draft directly from saved, verified results."""
from development import *
r=json.loads((ROOT/'results.json').read_text())
assert (ROOT/'verification.json').exists(), 'Run independent verification first.'
SRC=ROOT.parent/'source'
names={'week':'Same hour last week','ols':'Additive OLS','interaction':'Interaction regression','ridge':'Ridge','lasso':'Lasso','forest':'Random forest','pjm_cutoff':'PJM, prior-day 13:30'}
order=list(names)
def fmt(d,dec=2): return f"{d['value']:.{dec}f} [{d['low']:.{dec}f}, {d['high']:.{dec}f}]"
def stat(year,model='interaction',metric='gap_pjm',group='primary',dec=2):return fmt(r['years'][str(year)][group]['models'][model][metric],dec)
def table(rows,columns,header):
    return '\\begin{tabular}{'+columns+'}\n\\toprule\n'+header+' \\\\\n\\midrule\n'+'\n'.join(' & '.join(row)+' \\\\' for row in rows)+'\n\\bottomrule\n\\end{tabular}'
rows=[]
for m in order:
    rows.append([names[m]]+[stat(y,m,k) for y,k in [(2024,'mape'),(2024,'gap_pjm'),(2025,'mape'),(2025,'gap_pjm')]])
primary=table(rows,'lrrrr',r'Model & 2024 MAPE (\%) & Gap to PJM (pp) & 2025 MAPE (\%) & Gap to PJM (pp)')
secondary=table([[names[m],stat(2025,m,'mae',dec=0),stat(2025,m,'gap_ols')] for m in order],'lrr',r'Model & 2025 MAE (MW) & MAPE gap to additive OLS (pp)')
peak=table([[names[m],stat(2025,m,'mape','high_load'),stat(2025,m,'gap_pjm','high_load'),stat(2025,m,'gap_pjm','remaining_load')] for m in ['ols','interaction','pjm_cutoff']],'lrrr',r'Model & High-load MAPE (\%) & High-load gap (pp) & Other-hour gap (pp)')
timing24=fmt(r['years']['2024']['timing_difference_cutoff_minus_legacy'],3)
timing25=fmt(r['years']['2025']['timing_difference_cutoff_minus_legacy'],3)
block14=fmt(r['years']['2025']['block_sensitivity']['14']['models']['interaction']['gap_pjm'])
block28=fmt(r['years']['2025']['block_sensitivity']['28']['models']['interaction']['gap_pjm'])
text=r'''\documentclass{article}
\usepackage[preprint]{neurips_2026}
\usepackage[utf8]{inputenc}
\usepackage[T1]{fontenc}
\usepackage{amsmath,amssymb,booktabs,graphicx,array}
\usepackage[colorlinks=true,urlcolor=blue,citecolor=blue,linkcolor=blue]{hyperref}
\usepackage{url}
\title{How Close Can Simple Models Get to PJM's\\Next-Day Demand Forecast?}
\author{Dwight Koyner\\University of Pennsylvania\And Reider McFeely\\University of Pennsylvania}
\begin{document}
\maketitle
\begin{abstract}
How close can calendar features and load from at least 48 hours earlier get to PJM's next-day demand forecast? We compare six simple models with a PJM archive benchmark whose evaluation timestamp is no later than 13:30 Eastern on the previous calendar day. After tuning on 2019--2023 and comparing on 2024, we freeze the protocol and evaluate 2025. On 8,737 matched test hours, hour-by-weekday OLS attains 5.76\% mean absolute percentage error (MAPE), compared with 6.03\% for additive OLS and 1.67\% for PJM. Its improvement over additive OLS is 0.27 percentage points (paired 95\% interval 0.21--0.33), but its gap to PJM is 4.10 points (3.59--4.63). Expanded ridge and random-forest searches do not close that gap. Errors are especially large at high loads, and the gap varies by month and hour. Calendar interactions help, but these weather-free models remain substantially less accurate than the archive benchmark.
\end{abstract}

\section{Question and context}
PJM-wide electricity demand has predictable daily and weekly patterns, but also changes with conditions that a calendar cannot describe. We ask whether simple course models, given only calendar variables and lagged system load, can approach PJM's next-day forecast accuracy. Additive ordinary least squares (OLS) is our course baseline. We test whether a more flexible calendar specification, regularization, or a random forest improves on it, and measure the remaining gap to PJM on identical target hours.

This is a comparison of complete forecasting systems with different information sets. Our models have no weather inputs and use load observations at least 48 elapsed hours before the target. The archived PJM forecast may use other inputs and more recent information. Thus a measured performance gap does not isolate the value of an algorithm or of weather.

\paragraph{Related work.} Seasonal-naive forecasts and evaluation in chronological order are standard starting points in forecasting \citep{fpp}. Our weekly baseline repeats demand from 168 elapsed hours earlier, and our expanding-window validation respects time order. \citet{sobhani} study weather-station combinations for load prediction using a regression benchmark with calendar, weekday-by-hour, temperature, and temperature-interaction terms. Their design motivates our calendar interaction and makes weather a plausible omitted predictor. Our experiment neither reproduces their dataset nor tests whether adding weather explains PJM's advantage. The models use scikit-learn \citep{sklearn}; the contribution here is a reproducible timing-controlled comparison, not a new estimator.

\section{Data and information available at prediction time}
PJM Data Miner 2 is PJM's portal for public market and grid data, organized into searchable feeds with API access \citep{pjmactual,pjmforecast}. We use its hourly metered-load and historical load-forecast feeds to build a panel of 61,368 hours for 2019--2025, filtered to the PJM-wide RTO aggregate. The target is settled metered load in MW. UTC defines unique hours and load lags; calendar variables use Eastern time. The forecast archive retains multiple timestamped versions per target hour, enabling our cutoff comparison.

\newpage
\subsection{Primary benchmark: previous-day 13:30 Eastern}
For every target hour $t$ on local date $d$, define $c(d)$ as 13:30 Eastern on date $d-1$. Among RTO archive versions for $t$, choose the version with the latest recorded evaluation time $v$ satisfying
\[
v\leq c(d).
\]
The deadline is constructed in local calendar time and then converted to UTC, so a daylight saving transition cannot silently shift it by an hour. We call the selected value the \emph{PJM cutoff benchmark}. The archive's evaluation timestamp is our availability proxy; it does not establish the exact version posted in another PJM operational system.

There are 8,712 eligible hours in 2024 (99.18\%) and 8,737 in 2025 (99.74\%). Every model is compared on the same eligible hours. There is no EIA fallback in this primary analysis. The 2024 exclusions are January 21 (24 hours), March 10 (23), June 29 (24), and one hour on November 3. All 23 excluded 2025 hours are on March 9. Coverage is at least 98.91\% for each local hour in 2024 and 99.73\% in 2025. Selected-vintage leads range from 12.25 to 35.25 hours in 2024 and to 36.25 hours in 2025: a common prior-day cutoff intentionally has varying lead times across the target day.

The early draft's benchmark selected a version nearest to 24 hours before each target, allowing much shorter leads and filling missing forecasts from EIA. We retain it only as a timing sensitivity on the same primary hours. The cutoff-minus-legacy MAPE difference is @TIMING24@ points in 2024 and @TIMING25@ in 2025. Both paired intervals include zero; the small numerical change does not remove the need for a coherent prediction deadline.

\subsection{Chronological split and input timing}
We tune with five expanding-window validation quarters, from 2022 Q4 through 2023 Q4. Each fold uses only prior observations, with a 48-hour embargo before its validation boundary. Calendar categories are specified in advance; ridge/lasso scaling is fitted inside each training fold. We compare the six model families on 2024, then freeze the benchmark, hyperparameters, primary model, metrics, and diagnostics before evaluating 2025. The final models are refitted through 2024 with the same 48-hour embargo and held fixed throughout 2025.

Dropping the first 168 hours and applying the embargo gives 43,608 fitting rows for the 2024 comparison and 52,392 for the 2025 test. Lagged test-year actuals are used only after their associated historical intervals; this simulates daily forecast production, not a year-ahead forecast made on January 1. The newest input interval, beginning at $t-48$ hours, ends at $t-47$ hours and precedes the prior-day cutoff by at least 12.5 hours in 2025. These are settled readings, however, so their contemporaneous availability and revision history are not established.

The data package already contained an unrelated PJM-only exploratory analysis that included 2025. Accordingly, 2025 is held out for the course-model fitting choices and comparisons, but we do not describe the overall dataset as completely unseen. The six-way choice on 2024 can make development performance optimistic; the frozen 2025 evaluation is the principal result.

\section{Models and expanded tuning}
The weekly baseline predicts $y_{t-168}$. Additive OLS includes an intercept, reference-coded hour, weekday and month indicators, an observed federal-holiday indicator, and load lags of 48, 72 and 168 UTC hours: 44 encoded predictors plus the intercept. The selected lag set comes from the original three-candidate search (48; 48/168; 48/72/168) within the training years. The interaction model adds 138 hour-by-weekday terms to allow each weekday to have a different daily profile.

\newpage
Ridge and lasso use the additive design, standardized from training data; their intercept is unpenalized. Ridge minimizes squared residuals plus $\alpha\lVert\beta\rVert_2^2$, whereas lasso minimizes squared residuals divided by $2n$ plus $\alpha\lVert\beta\rVert_1$, so their alpha values are not directly comparable. The forest uses the same encoded predictors, 120 trees, and seed 4020. Every candidate is ranked by pooled hourly MAPE across the five folds, not an unweighted average of quarterly scores.

\begin{table}[h]
\centering\small
\caption{Expanded search, conducted entirely within 2019--2023. Settings are frozen before the 2025 evaluation. The OLS course baseline is included for reference.}
\label{tab:grid}
\begin{tabular}{p{0.19\linewidth}p{0.49\linewidth}p{0.23\linewidth}}
\toprule
Model & Candidate settings & Selected setting\\
\midrule
Additive OLS & Calendar and lag sets described above & Lags 48, 72, 168\\
Interaction OLS & Add hour $\times$ weekday to selected OLS & All 138 interactions\\
Ridge & $\alpha=10^k$, $k=-2,-1,\ldots,7$ & $\alpha=1000$\\
Lasso & $\alpha=10^k$, $k=-2,-1,\ldots,4$ & $\alpha=10$\\
Random forest & Depth $\{8,16,32,\mathrm{unlimited}\}$; minimum leaf $\{1,5,20,80\}$ & Depth 16, leaf 1\\
\bottomrule
\end{tabular}
\end{table}

The old ridge grid stopped at 1000; the expanded optimum remains 1000 and is now interior. Both forest dimensions were widened; depth 16 remains best while the selected minimum leaf decreases from 20 to 1, the smallest feasible leaf size. All 16 forest combinations were evaluated. The interaction OLS has the lowest pooled cross-validation MAPE and the lowest 2024 development MAPE, so it is the frozen primary model. No 2025 result is used to change these settings.

\subsection{Metrics and uncertainty}
For observed load $y_t>0$ and prediction $\widehat y_t$, the primary loss is $100|y_t-\widehat y_t|/y_t$. MAPE is its hourly average. A gap to PJM is the average paired difference between model and PJM losses on exactly the same hours, in percentage points (pp). We also report MAE in MW and paired gaps to additive OLS.

We draw 10,000 bootstrap samples of nonoverlapping seven-local-day blocks, anchored at January 1, with seed 4020. Both years have 53 blocks, including the last partial block. Each draw samples 53 blocks with replacement; its statistic is the sum of hourly losses divided by its resampled count of eligible hours. This preserves hourly weighting despite daylight saving changes, exclusions and the partial final block. The same draw is used for both sides of every comparison. Tables and figures show 2.5th and 97.5th percentiles, conditional on the fitted models. We interpret a paired difference as distinguishable from zero only when its interval excludes zero.

Month/hour summaries and high-load comparisons use these same block draws, restricted to the relevant hours. Their bands are exploratory pointwise intervals, not simultaneous confidence bands. Monthly estimates have only a few contributing blocks, and empty resampled subsets are omitted. We prespecify 14- and 28-day blocks as a sensitivity to longer error dependence. The intervals do not account for model selection or establish performance in another future year.

\section{Development and frozen test results}
Table~\ref{tab:main} compares all six course models and the cutoff benchmark. The 2025 interaction model improves on additive OLS by 0.27 points (paired 95\% interval 0.21--0.33). The corresponding 2024 improvement is 0.31 (0.23--0.39), but the latter is a development comparison after model selection. A flexible weekday-specific daily profile provides a small, consistent benefit.

\newpage
\begin{table}[h]
\centering\scriptsize\setlength{\tabcolsep}{3pt}
\caption{Primary comparisons on common PJM cutoff hours: $n=8{,}712$ in 2024 and $n=8{,}737$ in 2025. Each entry is estimate [95\% weekly-block interval]. Positive gaps mean worse accuracy than PJM.}
\label{tab:main}
@PRIMARY@
\end{table}

\begin{figure}[h]
\centering
\includegraphics[width=\linewidth]{figures/test_comparison.pdf}
\caption{Frozen 2025 results. Left: MAPE with 95\% weekly-block intervals. Right: paired gaps to PJM with the same resampling draws. All six course-model gaps are clearly positive. Marginal MAPE interval overlap is not used as a test of model differences.}
\label{fig:overall}
\end{figure}

The interaction model's 2025 gap to PJM is @TESTGAP@ points. It achieves 5.76\% MAPE while PJM achieves 1.67\%; these errors are far apart relative to paired uncertainty. The gap remains positive under 14-day blocks (@BLOCK14@) and 28-day blocks (@BLOCK28@). The choice of weekly block length therefore does not drive the main conclusion.

Regularization and the expanded forest do not produce a detectable gain over the additive baseline. In particular, the updated forest's 2024 OLS gap is @RF24@ points and its 2025 gap is @RF25@; both include zero. This revises the early draft's stronger statement that its narrower-grid forest was worse than OLS. Table~\ref{tab:secondary} reports paired comparisons directly and shows the secondary absolute-error scale.

\begin{table}[h]
\centering\small
\caption{Secondary 2025 results on the same 8,737 hours. Entries show estimate [95\% weekly-block interval]; a negative OLS gap favors that model.}
\label{tab:secondary}
@SECONDARY@
\end{table}

\newpage
\section{Where the gap remains}
\paragraph{Peak-load hours.} Before opening the test results, we fixed a high-load threshold of 110,969.816 MW, the 90th percentile of final training load. This identifies 1,462 matched hours in 2025. It is a fixed load threshold, not the top decile chosen from test outcomes. The interaction model's high-load MAPE is @PEAKMAPE@\%, with a PJM gap of @PEAKGAP@ points (Table~\ref{tab:peak}). It improves on OLS in this subset as well, but a large gap to PJM remains.

\begin{table}[h]
\centering\scriptsize\setlength{\tabcolsep}{4pt}
\caption{2025 high-load and remaining-hour diagnostics. High-load $n=1{,}462$; other-hour $n=7{,}275$. All gaps are to PJM on the indicated subset; brackets are paired 95\% weekly-block intervals.}
\label{tab:peak}
@PEAK@
\end{table}

\begin{figure}[h]
\centering
\includegraphics[width=0.97\linewidth]{figures/monthly_hourly_gaps.pdf}
\caption{MAPE gaps to the prior-day cutoff PJM benchmark by Eastern month and hour. Lines compare additive OLS with interaction OLS; shaded regions are pointwise 95\% weekly-block intervals. The zero line denotes equal MAPE to PJM. Monthly bands use few independent blocks and do not support precise rankings of months.}
\label{fig:diagnostics}
\end{figure}

\newpage
\paragraph{Season and time of day.} Figure~\ref{fig:diagnostics} shows the requested month and hour breakdowns for both development and test years. In 2025, the interaction gap is 6.19 [4.89, 8.51] points in August, 5.70 [4.60, 6.91] in February, and 2.12 [1.46, 2.61] in October. These are descriptive contrasts, not multiplicity-adjusted tests. Larger gaps in some hot and cold months are consistent with missing weather information, while wide month-level intervals and uneven summer behavior limit that interpretation. Differences in model structure, recent inputs and load regimes are also plausible explanations.

The hourly gap stays positive throughout the day and does not simply peak in the afternoon. The interaction allows weekday-specific shapes, but it cannot anticipate all day-to-day changes in demand. On the 11 observed federal-holiday dates in 2025 (264 matched hours), interaction MAPE is 7.49\% versus PJM's 1.86\%; we report this descriptively because there are too few independent holiday days for a reliable interval.

\section{Limitations and implications}
\paragraph{Information sets and causal interpretation.} We omit weather and weather forecasts entirely. The PJM advantage therefore cannot be attributed solely to a better model, nor can it be interpreted as a measured benefit of weather. The month and peak-load diagnostics identify useful targets for future modeling but do not identify a cause. A next experiment would add weather forecasts available by the same cutoff and evaluate them on a new untouched period, with all locations and transformations chosen using training data.

\paragraph{Retrospective inputs and archive semantics.} Meter readings are settled values rather than a reconstruction of the values available on each historical forecasting date. A 48-hour lag gives temporal separation but does not prove publication latency or revision safety. Similarly, an archive evaluation timestamp is not a verified receipt time in an operational forecasting system. We make the cutoff explicit and exclude missing benchmark hours instead of substituting another source with unknown issue time. Missing hours cluster around particular days, including daylight saving transitions, so the primary sample is not perfectly complete.

\paragraph{Scope and uncertainty.} Results concern one aggregate region and one frozen test year. The training period spans changing economic and demand conditions. A forest trained on past load levels can have different extrapolation behavior from a linear model, but our comparisons do not establish that this caused its errors. Weekly-block intervals allow short-range dependence; they do not remove seasonality, distribution change or post-selection uncertainty. Longer-block sensitivity supports the direction of the PJM gap, while the month/hour plots should remain exploratory. The prior PJM-only exposure to 2025 also limits a strict claim of a fully blind test.

\paragraph{Code and reproducibility.} The accompanying analysis package contains the code, saved predictions, figures, and a README with the reproduction record and run instructions.

\section{Conclusion}
Simple calendar and lag models improve substantially over repeating last week's load, and hour-by-weekday interactions give a modest, repeatable gain over additive OLS. They do not approach PJM's prior-day cutoff forecast in this experiment: the frozen 2025 interaction model has 5.76\% MAPE versus PJM's 1.67\%, leaving a paired gap of 4.10 points [3.59, 4.63]. The expanded regularization and forest searches do not close it. The practical next step is to test additional information under a matched availability rule on a new evaluation period, rather than tune further on 2025.

\clearpage
\begin{thebibliography}{9}
\bibitem[Hyndman and Athanasopoulos(2021)]{fpp} Rob J. Hyndman and George Athanasopoulos. \emph{Forecasting: Principles and Practice}, 3rd edition. OTexts, 2021. Chapter 5, seasonal-naive methods and time-series cross-validation. \url{https://otexts.com/fpp3/toolbox.html}.
\bibitem[Sobhani et~al.(2019)]{sobhani} Masoud Sobhani, Allison Campbell, Saurabh Sangamwar, Changlin Li, and Tao Hong. Combining weather stations for electric load forecasting. \emph{Energies}, 12(8):1510, 2019. \url{https://doi.org/10.3390/en12081510}.
\bibitem[Pedregosa et~al.(2011)]{sklearn} Fabian Pedregosa et al. Scikit-learn: Machine learning in Python. \emph{Journal of Machine Learning Research}, 12:2825--2830, 2011. \url{https://jmlr.org/papers/v12/pedregosa11a.html}.
\bibitem[PJM Interconnection(n.d.a)]{pjmactual} PJM Interconnection. Hourly metered load. Data Miner 2, \texttt{hrl\_load\_metered}. \url{https://dataminer2.pjm.com/feed/hrl_load_metered}.
\bibitem[PJM Interconnection(n.d.b)]{pjmforecast} PJM Interconnection. Historical load forecasts. Data Miner 2, \texttt{load\_frcstd\_hist}. \url{https://dataminer2.pjm.com/feed/load_frcstd_hist}.
\end{thebibliography}

\section*{Contributions and AI assistance}
Dwight Koyner supplied the metered-load and forecast archives obtained through PJM Data Miner 2; Reider McFeely coordinated this revision. OpenAI Codex assisted with coding, experiments, numerical checks, figures, source checking, and drafting.
\end{document}
'''
subs={'PRIMARY':primary,'SECONDARY':secondary,'PEAK':peak,'TIMING24':timing24,'TIMING25':timing25,'TESTGAP':stat(2025),'BLOCK14':block14,'BLOCK28':block28,'RF24':stat(2024,'forest','gap_ols'),'RF25':stat(2025,'forest','gap_ols'),'PEAKMAPE':stat(2025,'interaction','mape','high_load'),'PEAKGAP':stat(2025,'interaction','gap_pjm','high_load')}
for key,value in subs.items():text=text.replace('@'+key+'@',value)
text=text.replace('hour-by-weekday OLS','hour-by-weekday regression').replace('Interaction OLS','Interaction regression').replace('interaction OLS','interaction regression')
text=text.replace('All 138 interactions','138 added terms')
text=text.replace('A flexible weekday-specific daily profile provides a small, consistent benefit.', 'The implemented interaction regression provides a small, consistent benefit; its numerical truncation prevents attributing that gain to calendar terms alone.')
text=text.replace('The interaction model adds 138 hour-by-weekday terms to allow each weekday to have a different daily profile.', 'The interaction model adds 138 hour-by-weekday terms to allow each weekday to have a different daily profile. Both fits retain the original scikit-learn 1.9 relative singular-value cutoff of $10^{-6}$. The final additive fit retains all 44 directions; the interaction fit retains 176 of 182. Thus the latter is truncated least squares, rather than an unrestricted full-rank OLS fit. This frozen implementation is retained throughout; its gain combines calendar interactions with numerical truncation.')
text=text.replace('and hour-by-weekday interactions give a modest, repeatable gain over additive OLS.', 'and the implemented hour-by-weekday regression gives a modest, repeatable gain over additive OLS.')
text=text.replace('Calendar interactions help, but these weather-free models remain', 'The interaction regression helps, but these weather-free models remain')
assert '@PRIMARY@' not in text
text=text.replace("PJM-wide electricity demand has predictable daily and weekly patterns, but also changes with conditions that a calendar cannot describe. We ask whether simple course models, given only calendar variables and lagged system load, can approach PJM's next-day forecast accuracy. Additive ordinary least squares (OLS) is our course baseline. We test whether a more flexible calendar specification, regularization, or a random forest improves on it, and measure the remaining gap to PJM on identical target hours.", "We ask whether simple models using calendar variables and lagged system load can approach PJM's next-day forecast accuracy. Additive ordinary least squares (OLS) is our course baseline. We test calendar interactions, regularization and a random forest, then measure the remaining gap to PJM on identical hours.")
text=text.replace("This is a comparison of complete forecasting systems with different information sets. Our models have no weather inputs and use load observations at least 48 elapsed hours before the target. The archived PJM forecast may use other inputs and more recent information. Thus a measured performance gap does not isolate the value of an algorithm or of weather.", "Our models omit weather and use load at least 48 elapsed hours before the target. PJM may use other inputs and more recent information. This system-level performance gap therefore cannot isolate the value of an algorithm or of weather.")
text=text.replace("Seasonal-naive forecasts and evaluation in chronological order are standard starting points in forecasting \\citep{fpp}. Our weekly baseline repeats demand from 168 elapsed hours earlier, and our expanding-window validation respects time order.", "We use a weekly seasonal-naive baseline and chronological validation, standard forecasting practices \\citep{fpp}.")
text=text.replace("Their design motivates our calendar interaction and makes weather a plausible omitted predictor. Our experiment neither reproduces their dataset nor tests whether adding weather explains PJM's advantage. The models use scikit-learn \\citep{sklearn}; the contribution here is a reproducible timing-controlled comparison, not a new estimator.", "Their design motivates our calendar interaction and makes weather a plausible omitted predictor, without establishing that it explains our gap. The models use scikit-learn \\citep{sklearn}.")
text=text.replace(r'\citep{pjmactual,pjmforecast}',r'\citep{pjmdata}')
start=text.index(r'\bibitem[PJM Interconnection(n.d.a)]')
end=text.index(r'\end{thebibliography}',start)
text=text[:start]+r'''\bibitem[PJM Interconnection(n.d.)]{pjmdata} PJM Interconnection. \emph{Data Miner 2: platform overview and data feeds}. PJM's searchable public-data portal and API. This project uses Hourly Metered Load (\texttt{hrl\_load\_metered}) and Historical Load Forecasts (\texttt{load\_frcstd\_hist}). Accessed November 2026. Overview: \url{https://www.pjm.com/markets-and-operations/etools/data-miner-2/}. Feeds: \url{https://dataminer2.pjm.com/feed/hrl_load_metered}; \url{https://dataminer2.pjm.com/feed/load_frcstd_hist}.
'''+text[end:]
text=text.replace(r'\begin{tabular}{p{0.19\linewidth}p{0.49\linewidth}p{0.23\linewidth}}',r'\begin{tabular}{>{\raggedright\arraybackslash}p{0.19\linewidth}>{\raggedright\arraybackslash}p{0.49\linewidth}>{\raggedright\arraybackslash}p{0.23\linewidth}}')
text=text.replace(r'\centering\scriptsize\setlength',r'\centering\small\setlength')
(SRC/'draft.tex').write_text(text,encoding='utf-8')
video_block=r'''\maketitle
\vspace{-24pt}
\begin{center}
\small Video: \href{https://www.youtube.com/watch?v=OA7ElgTJlOw}{Watch the presentation (3:56)}
\end{center}
\vspace{-4pt}'''
paper_text=text.replace(r'\maketitle',video_block,1)
(SRC/'paper.tex').write_text(paper_text,encoding='utf-8')
print('Wrote NeurIPS draft and paper/video submission sources.')
