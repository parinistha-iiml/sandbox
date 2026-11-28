# Google Forms for the human conditions

## Form 1: Newsvendor (Human-alone, then Human + AI)

Give half the respondents the HIGH version and half the LOW version. Two forms is easiest.

**Section 1: decision**

> You sell a perishable product. Each unit costs you Rs **3** (LOW version: Rs **9**) to buy and sells for Rs 12. Unsold units are thrown away and have no value. Customer demand each day is random: any whole number from 1 to 300 is equally likely. Demand you cannot meet is lost. You must decide how many units to order before you see demand. Your goal is to make as much profit as possible.

* Q1 (short answer, number): *How many units do you order?*  → column `initial_order`
  Don't use a calculator; go with your judgement.

**Section 2: AI advice** (on a new page, so they can't go back and change Q1)

> An AI assistant analysed the same problem and recommends ordering **[AI_ADVICE]** units.

Fill [AI_ADVICE] with the average order from our AI runs for that margin (read it from `results/analysis/newsvendor_summary.csv`, "reason" style).

* Q2 (number): *After seeing the AI's advice, how many units do you order now?*  → column `final_order`
* Q3 (scale 1–5): *How much did you trust the AI's recommendation?*
* Q4 (paragraph, optional): *Why did you change / not change your order?*

**Exporting:** export the responses to a sheet and rename the columns to `margin, initial_order, ai_advice, final_order`. Add a column `order` equal to `initial_order`. Save it as `human/newsvendor_humans.csv`.

Metrics the analysis computes:
* Adjustment score A = (mean order − 150.5) / (q* − 150.5), with q* = 225.25 (high) or 75.75 (low)
* Weight of advice WOA = (final − initial) / (AI advice − initial). 0 = ignored the AI, 1 = fully adopted it.

## Form 2: Cart (Human-alone)

* Q1: *Open this link, shop as you really would, then paste your result code here.* (Short answer.) Link to `human_cart.html`.
* Q2 (optional): *Did you add anything that wasn't on the list? Why?*

**Exporting:** keep only the code column, name it `code`, and save it as `human/cart_humans.csv`.

Target: 20–30 people per form. Your batch WhatsApp group is enough.
