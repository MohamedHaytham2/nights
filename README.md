# Nights — will this booking hold?

A desk that scores a hotel reservation for cancellation risk before the guest arrives,
and says which field is moving the number. English by default, with an العربية switch
that mirrors the page to RTL.

## What it does

* A booking form: hotel, month, how far ahead it was booked, nights, guests, rate,
  deposit type, market segment, special requests, earlier cancellations, returning guest.
* A risk dial with the probability, a plain band (likely to hold / worth a check / likely
  to cancel), and the three fields that move the score most, each shown with the number
  it would become.
* A comparison that re-scores the same booking without the deposit column, so you can see
  the model is not riding on that one field.
* The measured numbers from the test year along the bottom.

## How to run

```bash
pip install -r requirements.txt
python train.py      # rebuilds model.joblib and results.json from hotels.csv (~15 s)
python app.py        # http://127.0.0.1:8060
python -m unittest test_app -q
```

`model.joblib` and `results.json` are committed, so `python app.py` works without
retraining. `hotels.csv` is the Hotel Booking Demand dataset (119,390 rows, Antonio,
Almeida and Nunes, 2019), downloaded from the TidyTuesday mirror.

## The split

By time, not at random: 78,703 bookings from 2015 and 2016 train, 40,687 from 2017 test.
A random split would let the model learn from the same season it is scored on, which is
not what a desk faces.

## Measured result (held-out 2017)

| | Value |
| --- | --- |
| ROC AUC | **0.853** |
| Average precision | 0.812 |
| Cancellation rate in the test year | 38.7% |
| Riskiest 10% (4,069 bookings): precision | **100%** |
| Cancellations caught in that 10% | 25.8% of all of them |
| Lift over the base rate | 2.58x |
| Same model without the deposit column | AUC 0.844, top-10% precision 95.3% |
| "Non Refund" bookings in the whole file | 14,587, of which **99.4%** cancelled |

## Limitations

- The deposit column carries a leak that is well known in this dataset: a "Non Refund"
  booking cancels 99.4% of the time, so a model that has it can look perfect on a slice.
  The page shows both the full model and the one without it, and the README reports both.
- The data is two Portuguese hotels in 2015–2017. Nothing here transfers to another hotel
  without retraining; the rates, the market mix and the deposit policy are theirs.
- A probability is not a decision. The page names the drivers so a desk can act on the
  reason, not just the number.
- No guest history is available, so a returning guest is a single yes/no flag rather than
  a record of what they did last time.

## In plain terms (for an interview)

**What is it?** A page that says how likely a booking is to be cancelled, and why.

**Why a time split?** Because a desk scores tomorrow's bookings with a model trained on
last year's. A random split scores the same seasons it learned from and flatters itself.

**How do you know it works?** On 2017, which the model never saw, it separates cancellations
from stays with an AUC of 0.853, and the riskiest tenth of bookings it flags were all
cancelled, 2.58x the base rate.

**What is the honest weak point?** The deposit column nearly gives the answer away in this
dataset. I report the model without it too (AUC 0.844, 95.3% precision in the top tenth)
rather than quoting the perfect-looking slice.

**What next?** Add the hotel's own occupancy and rate history, score at booking time and
again a week before arrival, and let the desk record what actually happened so the model
can be checked against reality.

Data: Hotel Booking Demand (Antonio, Almeida and Nunes, 2019), via the TidyTuesday mirror.
Code written from scratch for this repo.
