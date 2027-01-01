# Bike rentals by time of day

Does the time of day change the pattern of bike rentals on working days and days
off? Compare Capital Bikeshare rentals in Washington, DC, in 2011–2012 using
the [UCI Bike Sharing Dataset](https://doi.org/10.24432/C5W894) by Hadi Fanaee-T
(CC BY 4.0).

From this example directory, download and run:

```sh
curl -fL https://archive.ics.uci.edu/static/public/275/bike+sharing+dataset.zip -o bike-sharing.zip
python -m pip install scitex-stats
python analyze.py bike-sharing.zip output
cd output
scitex-stats generate-report paired.csv --design within --out report.html --format html,md
```

- `paired.csv` contains the mean daily totals for working days and days off
  (weekends and holidays), paired within each of 104 complete weeks.
  The daily comparison found no clear difference (paired t-test, p = .103).
- `hourly.csv` contains the mean rentals, number of paired weeks, raw p-values
  and adjusted p-values for all 24 hours. At 03:00 and 04:00 one week has no
  recorded working-day value and is omitted. Unrecorded hours are not filled
  with zeros. Each retained week is weighted equally.
- At a 5% threshold, 23 of the 24 hours showed a difference after one
  Benjamini–Yekutieli false discovery rate adjustment across all hourly
  paired t-tests. This adjustment accommodates dependence among the hourly
  tests. The daily test is a separate comparison.
- `report.html` and `report.md` show the daily comparison with the figure,
  method and report-ready result. The data are observational and the tests
  treat week pairs as independent. These results are exploratory.

Verified with SciTeX Stats 1.10.1.
