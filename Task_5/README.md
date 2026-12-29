# Task 6: Supplier Risk Review and Tabletop Exercise

> **For your certificate you only need the steps in START-HERE.md.** This file describes the full version. It is optional.

Torodo Internship · Cyber Security · Task 6 · Level: Capstone · about 30 hours

## The situation

Ghatpath Coach Lines (fictional) gives its passengers' data to ten other companies. Each of them answered a security form, and almost every answer is "yes".

Your own notes say something else. One supplier shares a login among six people. Another keeps phone numbers for two years after the contract ends. The company that hosts everything has never tried to restore a backup.

The owner will spend Rs 12,00,000 on security next year and wants to know where it helps most. And she has a question that nobody likes: if a newspaper calls on Friday evening, what do we do?

## What's in the kit

| File | What it is |
| --- | --- |
| `suppliers.csv` | Ten suppliers with the data and the access that they have. 10 rows: `supplier`, `service`, `our_data`, `records`, `yearly_cost_inr`, `access`, `we_can_work_without_it_for_a_day`. |
| `answers.csv` | What each supplier answered to eight security questions. 80 rows: `supplier`, `question_no`, `question`, `answer`, `comment`. |
| `evidence.csv` | Notes, contract lines and logs that we collected ourselves. 10 rows: `id`, `supplier`, `what_we_found`. |
| `risks.csv` | Six risks with the chance in one year and a range of loss. The real loss is inside the range nine times out of ten. 6 rows: `id`, `what_could_happen`, `chance_in_a_year`, `loss_low_inr`, `loss_high_inr`. |
| `measures.csv` | Eight measures with their effect, cost and time. The budget is Rs 12,00,000. 8 rows: `id`, `measure`, `helps_with`, `lowers_the_chance_by_pct`, `cost_first_year_inr`, `weeks`. |
| `review_rules.md` | How to group, check, calculate and practise. **Read this first.** |
| `contract_extract.md` | Five parts of one supplier contract, to be improved. |
| `internship_report_guide.md` | How to write the internship report and slides your college will ask for, with a section-by-section outline. |

## Steps

1. Read review_rules.md. Group the ten suppliers into levels A, B and C, with a one-line reason for each.
2. Draw where passenger and staff data goes: who gets what, how and why. Mark data that a supplier does not need.
3. Check the answers against the evidence. Mark each one as confirmed, claimed, wrong or no.
4. Write the review of each level A and B supplier on half a page: what is good, what is wrong, what we ask for and by when.
5. Write the mail to the two suppliers with the most serious problems. Be firm and polite, and ask for something that you can check.
6. Build the loss simulation with the rules given. Test it with one simple case whose answer you can work out by hand.
7. Report the average yearly loss and the loss of a bad year. Show which risks matter most and how unsure the numbers are.
8. Compare the measures: cost, effect and time. Find the best set inside the budget, and explain why the most expensive product is or is not in it.
9. Improve the five contract parts in plain words. Say what you would accept if the supplier refuses.
10. Prepare the tabletop: story with five new facts, questions for each role, what to write down and how to end it.
11. Lead the tabletop with at least four people. Record decisions with times and the points where nobody knew what to do.
12. Write the incident plan for a supplier problem (two pages): first hour, first day, who decides, who speaks and what passengers are told. Check the duties under the Digital Personal Data Protection Act and the CERT-In directions, and write down the date of your sources.
13. Make the plan for 12 months, with owners, dates and how you will know that it works.
14. Present it to the owner in five slides.
15. Bring your internship report and slides up to date: add a section on this project (what was asked, what you did, the result, what went wrong and what you learned), refresh the introduction and conclusion, and practise the talk. The guide says how the length grows with each project. Follow internship_report_guide.md.

## Deliverables

- Public GitHub repository or public Drive folder with everything, and a README
- supplier_levels.csv, data_map.png and answers_checked.csv
- reviews/ with half a page for each level A and B supplier, and the two mails
- The simulation with its test, results and loss_report.md
- measures_compared.csv and plan_12_months.csv
- contract_changes.md with old text, new text and the minimum you would accept
- tabletop/ with the story, the record and the list of what must change
- incident_plan.pdf (two pages) and owner_slides.pdf (five slides)
- internship_report (PDF or .md) and slides, updated with this project, in the same place as the rest of your work

## How to submit

Put everything in one public GitHub repository or one public Google Drive folder. Open the link in a private or incognito window to check that it opens without signing in. Leave out the real names of the people who took part in your tabletop. Paste the link into the Task 6 box on your Torodo dashboard. Do not upload files to Torodo. A person reviews every submission within 24 hours. If something needs fixing, you'll get specific notes and can resubmit.

## Acceptance criteria

Your reviewer will check:

1. All files open without a login.
2. The level of each supplier follows the rules, and all seven answers that the evidence contradicts are found.
3. Each review asks for something that can be checked, with a date.
4. The average yearly loss and the bad-year loss are close to the reviewer's, and the test case is shown.
5. The chosen measures stay inside Rs 12,00,000, and their effects are multiplied and not added.
6. The tabletop was held with at least four people, its record has times, and at least four changes came out of it.
7. The incident plan names roles, the first hour and the message to passengers, and gives dated sources for legal duties.
8. The internship report has a section on this project with its result and an honest account of what went wrong, and the slides cover it in a talk of five to eight minutes.

## Self-check before you submit

- Which supplier could stop the company tomorrow?
- What did you believe without evidence?
- How would the owner explain your choice to her accountant?
- What did the tabletop show that the papers did not?
- Who calls the newspaper back on Friday, and what may they say?

## Tools

Free tools only: Python 3 or a spreadsheet, draw.io or another free drawing tool, LibreOffice or Google Docs, Git and a free GitHub account.

---

Data notice: all data is synthetic and created for Torodo. Ghatpath Coach Lines, its staff, suppliers, systems, sign-ins and contracts and every person, number and record in this kit are fictional. Network addresses are from ranges reserved for documentation. This is defensive work on files: never test, scan or sign in to a system that is not yours.
