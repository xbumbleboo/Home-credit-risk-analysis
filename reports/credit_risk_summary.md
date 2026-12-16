# Who is most likely to default, and where should we tighten? (summary for non-specialists)

**Data:** 307,511 approved consumer-loan applications from Home Credit (Kaggle "Home Credit Default Risk"), plus the applicants' credit-bureau records and their earlier loans with Home Credit. **8.07%** of applicants had payment difficulties ("defaulted" below).

## 1. What we found

| Risk signal | Riskiest group | Default rate | vs. average 8.07% |
|---|---|---|---|
| External credit score (`EXT_SOURCE_2`) | lowest band (< 0.2), 9% of applicants | **18.8%** | 2.3× |
| Low-skill laborers (occupation) | 0.7% of applicants | **17.2%** | 2.1× |
| Previous refusals at Home Credit | refused 4+ times, 6% of applicants | **13.3%** | 1.65× |
| Under 35 **and** < 3 years in current job | 13% of applicants, **20% of all defaults** | **12.4%** | 1.5× |
| Loan larger than the goods price | credit-to-goods > 1.2, 21% of applicants | **11.7%** | 1.45× |
| Region rating | worst region rating (3), 14% of applicants | **11.4%** | 1.4× |
| Past repayment at Home Credit | late on 10%+ of earlier instalments, 26% | **10.9%** | 1.3× |

Two results go against intuition and are worth knowing:
- **Payment-to-income barely matters** (7.3% to 8.8% across all bands). The most likely reason is that the lender already limits loan size by income, so very stretched applicants were never approved and are not in this data.
- **Pensioners default less (5.4%)** than working applicants (9.6%), even though they have no employment tenure.

These are associations, not causes. For example, age itself does not cause default; it is linked with income stability and job tenure.

## 2. A simple scorecard

We built a points-based scorecard (logistic regression on 18 explainable features). Every applicant gets a score where **higher = safer**, and every point can be traced to a customer attribute.

- **AUC 0.75, KS 0.37** on customers the model never saw (typical range for application scorecards). Without the three external credit scores the AUC drops to **0.70**, so the lender's own data adds real value but external bureau scores matter a lot.
- The scores are well calibrated: in the riskiest 10% of scores, the model predicts 26.2% defaults and **26.2%** actually defaulted. In the safest 10%, it predicts 1.2% and 1.4% defaulted.
- Gender and age were excluded from the final scorecard (gender for fairness and legal reasons; age because it overlapped with tenure and gave an unexplainable negative weight).

## 3. Where to tighten: cutoff options

If the lender rejects applicants with the lowest scores (results on the held-out test set):

| Option | Reject lowest | Approval rate | Default rate of approved loans | Defaults avoided | Credit losses avoided* | Good customers turned away per default avoided |
|---|---|---|---|---|---|---|
| Today | 0% | 100% | 8.1% | – | – | – |
| A | 5% | 95% | 6.9% | 19% | 15% | 2.3 |
| **B** | **10%** | **90%** | **6.1%** | **31%** | **27%** | **2.8** |
| C | 20% | 81% | 5.0% | 50% | 44% | 3.8 |

\*assuming 45% of the loan amount is lost when a customer defaults (Basel standard value for unsecured loans; real figure comes from the lender's collection data).

**Recommendation: Option B as a starting point.** Rejecting the lowest-scoring 10% cuts the default rate of the approved book from 8.1% to 6.1% and avoids almost a third of defaults, while every extra step costs progressively more good customers per default avoided (2.3 → 2.8 → 3.8). The rejected 10% look like this: median age 34 (vs. 44), median job tenure 2.7 years (vs. 4.8), 35% have been refused 2+ times before (vs. 16%), 46% were late on 10%+ of past instalments (vs. 24%).

Before any rule goes live it should be tested on a small share of new applications, because this data contains only approved customers (we cannot see how previously rejected people would have behaved) and has no dates to test on a later period.

## 4. Limits of this analysis
- Only approved applications → cutoff effects are estimates (reject-inference problem).
- No calendar dates → random train/test split instead of an out-of-time test; the vintage analysis uses time *relative to each customer's application*.
- No interest rates → profit per loan cannot be calculated, so options are compared on volume and losses only.
- External scores are anonymised; we do not know exactly what they contain.
