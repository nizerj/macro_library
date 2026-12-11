Local copies of the GUI's JavaScript libraries, so MacroSeries Studio works without internet.

chart.umd.min.js   Chart.js 4.4.1   (MIT License, see LICENSE-chartjs.md)   - npm package chart.js@4.4.1, dist/chart.umd.js
papaparse.min.js   PapaParse 5.4.1  (MIT License, see LICENSE-papaparse.txt) - npm package papaparse@5.4.1

index.html loads these first and falls back to the CDN. To refresh them: macro-lib vendor-web --force
