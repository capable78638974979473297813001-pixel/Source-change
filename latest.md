# Payroll source watch

Captured at 2027-01-01T16:19:02+00:00.

| Attempted | Changed | Failed | Partial | Unchanged | Baseline | Deferred |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 171 | 171 | 0 | 0 | 0 | 0 | 0 |

## Schedule

Due 4:00 a.m. Eastern (2027-01-01T09:00:00+00:00). Started 2027-01-01T16:19:02+00:00, 439 minutes after the due time. Trigger: schedule.

## Official source health

| Area | Sources | Readable | Partial | Failed | Why sources failed |
| --- | ---: | ---: | ---: | ---: | --- |
| tax rates | 149 | 149 | 0 | 0 | none |
| minimum wage | 19 | 19 | 0 | 0 | none |
| garnishments | 3 | 3 | 0 | 0 | none |

## Payroll tax engine

Live checkout unavailable. This run used standalone public agency sources.

## Paycheck impact

Check date 2027-01-01 Eastern.

Official comparisons are unavailable because the workflow could not read the payroll engine.

### Verified discrepancies affecting paychecks today (0)


### Verified future changes (0)


### Official comparisons that need review (0)


### Possible changes in published figures (2)

- Removed figures $10.85, $11.41, $11.85, $12.77, $13.73, $14.42, $15.1, $15.15, $15.16, $15.23, $15.92, $16.9, $16.94, $17.13, $4000, $405000, $500000 · added $11.2, $11.4, $11.87, $12.3, $13.75, $14.91, $15.26, $15.65, $15.7, $15.71, $16.25, $16.48, $17.4, $17.48, $17.73, $419000 · <https://www.dol.gov/agencies/whd/minimum-wage/state>
- Removed figures $10.56, $10.64, $10.85, $11.41, $11.85, $12.11, $12.14, $12.15, $12.87, $13.73, $14.42, $15.1, $15.15, $15.16, $15.23, $15.92, $16.9, $16.94, $17.13, $191, $4.2, $5.15, $5.49, $5.5, $5.9 · added $11.1, $11.2, $11.4, $11.62, $11.87, $12.3, $12.65, $12.69, $13.11, $13.13, $13.75, $14.91, $15.26, $15.65, $15.7, $15.71, $16.25, $16.48, $17.4, $17.48, $17.73, $199, $4.8, $5.7, $6.15 (and 13 more) · <https://www.dol.gov/agencies/whd/state/minimum-wage/tipped>

All source changes, including page design, appear in the full report below. This check produces reports only.


## Changed sources

- Pennsylvania DCED local withholding and PSD lookup — <https://apps.dced.pa.gov/Munstats-public/FindLocalTax.aspx>
  - raw response · [before](changes/c11aa0dcf6a76aeb82060fdd/body.before.aspx) · [after](changes/c11aa0dcf6a76aeb82060fdd/body.after.aspx) · [diff](changes/c11aa0dcf6a76aeb82060fdd/body.diff)
  - rendered HTML · [before](changes/c11aa0dcf6a76aeb82060fdd/dom.before.html) · [after](changes/c11aa0dcf6a76aeb82060fdd/dom.after.html) · [diff](changes/c11aa0dcf6a76aeb82060fdd/dom.diff)
  - computed styles and layout · [before](changes/c11aa0dcf6a76aeb82060fdd/styles.before.json) · [after](changes/c11aa0dcf6a76aeb82060fdd/styles.after.json) · [diff](changes/c11aa0dcf6a76aeb82060fdd/styles.diff)
  - HTTP headers and redirects · [before](changes/c11aa0dcf6a76aeb82060fdd/wire.before.json) · [after](changes/c11aa0dcf6a76aeb82060fdd/wire.after.json) · [diff](changes/c11aa0dcf6a76aeb82060fdd/wire.diff)
- https://ksrevenue.gov/pdf/audit.pdf — <https://ksrevenue.gov/pdf/audit.pdf>
  - HTTP headers and redirects · [before](changes/3eefa04a36f9718e005867c3/wire.before.json) · [after](changes/3eefa04a36f9718e005867c3/wire.after.json) · [diff](changes/3eefa04a36f9718e005867c3/wire.diff)
- https://ksrevenue.gov/pdf/do41.pdf — <https://ksrevenue.gov/pdf/do41.pdf>
  - HTTP headers and redirects · [before](changes/0b743d04228296b1448b48af/wire.before.json) · [after](changes/0b743d04228296b1448b48af/wire.after.json) · [diff](changes/0b743d04228296b1448b48af/wire.diff)
- https://ksrevenue.gov/pdf/do5.pdf — <https://ksrevenue.gov/pdf/do5.pdf>
  - HTTP headers and redirects · [before](changes/d5e351906ca0fd15bd73b312/wire.before.json) · [after](changes/d5e351906ca0fd15bd73b312/wire.after.json) · [diff](changes/d5e351906ca0fd15bd73b312/wire.diff)
- https://ksrevenue.gov/pdf/k-4.pdf — <https://ksrevenue.gov/pdf/k-4.pdf>
  - HTTP headers and redirects · [before](changes/24acd7ebc0304fb61799ae4d/wire.before.json) · [after](changes/24acd7ebc0304fb61799ae4d/wire.after.json) · [diff](changes/24acd7ebc0304fb61799ae4d/wire.diff)
- HHS state child support income withholding guide — <https://ocsp.acf.hhs.gov/irg/irgpdf.pdf?addrClassType=EMP&addrType=EIW&geoType=OGP&groupCode=EMP>
  - raw response · [before](changes/8dbe7e300404deecd22fae71/body.before.pdf) · [after](changes/8dbe7e300404deecd22fae71/body.after.pdf)
  - HTTP headers and redirects · [before](changes/8dbe7e300404deecd22fae71/wire.before.json) · [after](changes/8dbe7e300404deecd22fae71/wire.after.json) · [diff](changes/8dbe7e300404deecd22fae71/wire.diff)
- Delaware pension and retirement distribution withholding: Delaware Office of Pensions Pension Plan Income Tax Withholding Election Form in lieu of W-4P \(federal and state elections on monthly pension\) — <https://open.omb.delaware.gov/forms/TaxWithholdingElection.pdf>
  - HTTP headers and redirects · [before](changes/4ddd28747f95d4e4dba7eb8d/wire.before.json) · [after](changes/4ddd28747f95d4e4dba7eb8d/wire.after.json) · [diff](changes/4ddd28747f95d4e4dba7eb8d/wire.diff)
- https://oui.doleta.gov/dmstree/pl/blue\_book.pdf — <https://oui.doleta.gov/dmstree/pl/blue_book.pdf>
  - HTTP headers and redirects · [before](changes/3a9411b5dec865830fbda543/wire.before.json) · [after](changes/3a9411b5dec865830fbda543/wire.after.json) · [diff](changes/3a9411b5dec865830fbda543/wire.diff)
- https://oui.doleta.gov/dmstree/pl/brown\_book.pdf — <https://oui.doleta.gov/dmstree/pl/brown_book.pdf>
  - HTTP headers and redirects · [before](changes/4f02de60627b5193fc85fe9d/wire.before.json) · [after](changes/4f02de60627b5193fc85fe9d/wire.after.json) · [diff](changes/4f02de60627b5193fc85fe9d/wire.diff)
- https://oui.doleta.gov/dmstree/pl/orangebookhr14705.pdf — <https://oui.doleta.gov/dmstree/pl/orangebookhr14705.pdf>
  - HTTP headers and redirects · [before](changes/a93401237a5a29aae52695e4/wire.before.json) · [after](changes/a93401237a5a29aae52695e4/wire.after.json) · [diff](changes/a93401237a5a29aae52695e4/wire.diff)
- https://oui.doleta.gov/dmstree/pl/pl\_94-566.pdf — <https://oui.doleta.gov/dmstree/pl/pl_94-566.pdf>
  - HTTP headers and redirects · [before](changes/bc22e1dcab12b3f4aa69b1de/wire.before.json) · [after](changes/bc22e1dcab12b3f4aa69b1de/wire.after.json) · [diff](changes/bc22e1dcab12b3f4aa69b1de/wire.diff)
- https://oui.doleta.gov/unemploy/EB\_law\_for\_web.pdf — <https://oui.doleta.gov/unemploy/EB_law_for_web.pdf>
  - HTTP headers and redirects · [before](changes/6ec5f56a8390631add4972e1/wire.before.json) · [after](changes/6ec5f56a8390631add4972e1/wire.after.json) · [diff](changes/6ec5f56a8390631add4972e1/wire.diff)
- https://oui.doleta.gov/unemploy/content/sigpros/2020-2029/July2026.pdf — <https://oui.doleta.gov/unemploy/content/sigpros/2020-2029/July2026.pdf>
  - HTTP headers and redirects · [before](changes/30d1a120a61b85993b547146/wire.before.json) · [after](changes/30d1a120a61b85993b547146/wire.after.json) · [diff](changes/30d1a120a61b85993b547146/wire.diff)
- https://oui.doleta.gov/unemploy/content/strpt/2022/strpt22-Cumulative.pdf — <https://oui.doleta.gov/unemploy/content/strpt/2022/strpt22-Cumulative.pdf>
  - HTTP headers and redirects · [before](changes/fdb908d096420db3e66ddd26/wire.before.json) · [after](changes/fdb908d096420db3e66ddd26/wire.after.json) · [diff](changes/fdb908d096420db3e66ddd26/wire.diff)
- https://oui.doleta.gov/unemploy/docs/app\_form.pdf — <https://oui.doleta.gov/unemploy/docs/app_form.pdf>
  - HTTP headers and redirects · [before](changes/812675d40413766f4aba1908/wire.before.json) · [after](changes/812675d40413766f4aba1908/wire.after.json) · [diff](changes/812675d40413766f4aba1908/wire.diff)
- https://oui.doleta.gov/unemploy/docs/final\_credit\_states\_2026.xlsx — <https://oui.doleta.gov/unemploy/docs/final_credit_states_2026.xlsx>
  - HTTP headers and redirects · [before](changes/f615e066ce4159a443e002af/wire.before.json) · [after](changes/f615e066ce4159a443e002af/wire.after.json) · [diff](changes/f615e066ce4159a443e002af/wire.diff)
- https://oui.doleta.gov/unemploy/docs/reduced\_credit\_states\_2010-2025.xlsx — <https://oui.doleta.gov/unemploy/docs/reduced_credit_states_2010-2025.xlsx>
  - HTTP headers and redirects · [before](changes/c7d43c9ff985d90c98e56637/wire.before.json) · [after](changes/c7d43c9ff985d90c98e56637/wire.after.json) · [diff](changes/c7d43c9ff985d90c98e56637/wire.diff)
- U.S. Department of Labor FUTA credit reductions — <https://oui.doleta.gov/unemploy/futa_credit.asp>
  - raw response · [before](changes/9a4213cb6bb2e097d5107d4d/body.before.asp) · [after](changes/9a4213cb6bb2e097d5107d4d/body.after.asp) · [diff](changes/9a4213cb6bb2e097d5107d4d/body.diff)
  - rendered HTML · [before](changes/9a4213cb6bb2e097d5107d4d/dom.before.html) · [after](changes/9a4213cb6bb2e097d5107d4d/dom.after.html) · [diff](changes/9a4213cb6bb2e097d5107d4d/dom.diff)
  - computed styles and layout · [before](changes/9a4213cb6bb2e097d5107d4d/styles.before.json) · [after](changes/9a4213cb6bb2e097d5107d4d/styles.after.json) · [diff](changes/9a4213cb6bb2e097d5107d4d/styles.diff)
  - loaded resources · [before](changes/9a4213cb6bb2e097d5107d4d/assets.before.json) · [after](changes/9a4213cb6bb2e097d5107d4d/assets.after.json) · [diff](changes/9a4213cb6bb2e097d5107d4d/assets.diff)
  - HTTP headers and redirects · [before](changes/9a4213cb6bb2e097d5107d4d/wire.before.json) · [after](changes/9a4213cb6bb2e097d5107d4d/wire.after.json) · [diff](changes/9a4213cb6bb2e097d5107d4d/wire.diff)
- U.S. Department of Labor state unemployment law comparison — <https://oui.doleta.gov/unemploy/laws.asp>
  - raw response · [before](changes/4948adb6bcb20c2a313f8f0b/body.before.asp) · [after](changes/4948adb6bcb20c2a313f8f0b/body.after.asp) · [diff](changes/4948adb6bcb20c2a313f8f0b/body.diff)
  - rendered HTML · [before](changes/4948adb6bcb20c2a313f8f0b/dom.before.html) · [after](changes/4948adb6bcb20c2a313f8f0b/dom.after.html) · [diff](changes/4948adb6bcb20c2a313f8f0b/dom.diff)
  - computed styles and layout · [before](changes/4948adb6bcb20c2a313f8f0b/styles.before.json) · [after](changes/4948adb6bcb20c2a313f8f0b/styles.after.json) · [diff](changes/4948adb6bcb20c2a313f8f0b/styles.diff)
  - loaded resources · [before](changes/4948adb6bcb20c2a313f8f0b/assets.before.json) · [after](changes/4948adb6bcb20c2a313f8f0b/assets.after.json) · [diff](changes/4948adb6bcb20c2a313f8f0b/assets.diff)
  - HTTP headers and redirects · [before](changes/4948adb6bcb20c2a313f8f0b/wire.before.json) · [after](changes/4948adb6bcb20c2a313f8f0b/wire.after.json) · [diff](changes/4948adb6bcb20c2a313f8f0b/wire.diff)
- https://oui.doleta.gov/unemploy/pdf/agree\_us\_and\_canada.pdf — <https://oui.doleta.gov/unemploy/pdf/agree_us_and_canada.pdf>
  - HTTP headers and redirects · [before](changes/6f73dcc698c5a2db9a5829b2/wire.before.json) · [after](changes/6f73dcc698c5a2db9a5829b2/wire.after.json) · [diff](changes/6f73dcc698c5a2db9a5829b2/wire.diff)
- https://oui.doleta.gov/unemploy/pdf/chronfedlaws.pdf — <https://oui.doleta.gov/unemploy/pdf/chronfedlaws.pdf>
  - HTTP headers and redirects · [before](changes/537d7012028e2e24645899f2/wire.before.json) · [after](changes/537d7012028e2e24645899f2/wire.after.json) · [diff](changes/537d7012028e2e24645899f2/wire.diff)
- https://oui.doleta.gov/unemploy/pdf/istate\_agree\_bene\_payment.pdf — <https://oui.doleta.gov/unemploy/pdf/istate_agree_bene_payment.pdf>
  - HTTP headers and redirects · [before](changes/c5ffb14c2c7859c3897b5f8b/wire.before.json) · [after](changes/c5ffb14c2c7859c3897b5f8b/wire.after.json) · [diff](changes/c5ffb14c2c7859c3897b5f8b/wire.diff)
- https://oui.doleta.gov/unemploy/pdf/istate\_agree\_greatlakes.pdf — <https://oui.doleta.gov/unemploy/pdf/istate_agree_greatlakes.pdf>
  - HTTP headers and redirects · [before](changes/69b5b774fb5530cc35464237/wire.before.json) · [after](changes/69b5b774fb5530cc35464237/wire.after.json) · [diff](changes/69b5b774fb5530cc35464237/wire.diff)
- https://oui.doleta.gov/unemploy/pdf/istate\_agree\_maritime.pdf — <https://oui.doleta.gov/unemploy/pdf/istate_agree_maritime.pdf>
  - HTTP headers and redirects · [before](changes/42e7f06092f4a8428439ce29/wire.before.json) · [after](changes/42e7f06092f4a8428439ce29/wire.after.json) · [diff](changes/42e7f06092f4a8428439ce29/wire.diff)
- https://oui.doleta.gov/unemploy/pdf/istate\_agree\_recip\_cov.pdf — <https://oui.doleta.gov/unemploy/pdf/istate_agree_recip_cov.pdf>
  - HTTP headers and redirects · [before](changes/22f332f9d77f16abc540572d/wire.before.json) · [after](changes/22f332f9d77f16abc540572d/wire.after.json) · [diff](changes/22f332f9d77f16abc540572d/wire.diff)
- https://oui.doleta.gov/unemploy/pdf/partnership.pdf — <https://oui.doleta.gov/unemploy/pdf/partnership.pdf>
  - HTTP headers and redirects · [before](changes/d36331ddd8360c96ec5505f5/wire.before.json) · [after](changes/d36331ddd8360c96ec5505f5/wire.after.json) · [diff](changes/d36331ddd8360c96ec5505f5/wire.diff)
- https://oui.doleta.gov/unemploy/pdf/section301info.pdf — <https://oui.doleta.gov/unemploy/pdf/section301info.pdf>
  - HTTP headers and redirects · [before](changes/617e97723abd12bcd3f5b8c6/wire.before.json) · [after](changes/617e97723abd12bcd3f5b8c6/wire.after.json) · [diff](changes/617e97723abd12bcd3f5b8c6/wire.diff)
- U.S. Department of Labor state unemployment insurance laws — <https://oui.doleta.gov/unemploy/statelaws.asp>
  - raw response · [before](changes/3044181771e0336d2808e052/body.before.asp) · [after](changes/3044181771e0336d2808e052/body.after.asp) · [diff](changes/3044181771e0336d2808e052/body.diff)
  - rendered HTML · [before](changes/3044181771e0336d2808e052/dom.before.html) · [after](changes/3044181771e0336d2808e052/dom.after.html) · [diff](changes/3044181771e0336d2808e052/dom.diff)
  - computed styles and layout · [before](changes/3044181771e0336d2808e052/styles.before.json) · [after](changes/3044181771e0336d2808e052/styles.after.json) · [diff](changes/3044181771e0336d2808e052/styles.diff)
  - loaded resources · [before](changes/3044181771e0336d2808e052/assets.before.json) · [after](changes/3044181771e0336d2808e052/assets.after.json) · [diff](changes/3044181771e0336d2808e052/assets.diff)
  - HTTP headers and redirects · [before](changes/3044181771e0336d2808e052/wire.before.json) · [after](changes/3044181771e0336d2808e052/wire.after.json) · [diff](changes/3044181771e0336d2808e052/wire.diff)
- Delaware pension and retirement distribution withholding: Division of Revenue Employer's Guide, Section 12 Deferred Compensation - state withholding on retirement plan/annuity distributions follows federal requirement, voluntary election, W-4P handling — <https://revenue.delaware.gov/employers-guide-withholding-regulations-employers-duties/>
  - rendered HTML · [before](changes/d379df562ea627ee961ecee3/dom.before.html) · [after](changes/d379df562ea627ee961ecee3/dom.after.html) · [diff](changes/d379df562ea627ee961ecee3/dom.diff)
  - computed styles and layout · [before](changes/d379df562ea627ee961ecee3/styles.before.json) · [after](changes/d379df562ea627ee961ecee3/styles.after.json) · [diff](changes/d379df562ea627ee961ecee3/styles.diff)
  - loaded resources · [before](changes/d379df562ea627ee961ecee3/assets.before.json) · [after](changes/d379df562ea627ee961ecee3/assets.after.json) · [diff](changes/d379df562ea627ee961ecee3/assets.diff)
  - HTTP headers and redirects · [before](changes/d379df562ea627ee961ecee3/wire.before.json) · [after](changes/d379df562ea627ee961ecee3/wire.after.json) · [diff](changes/d379df562ea627ee961ecee3/wire.diff)
- https://revenuefiles.delaware.gov/docs/bi-wk.pdf — <https://revenuefiles.delaware.gov/docs/bi-wk.pdf>
  - HTTP headers and redirects · [before](changes/3f0c89bdf52563cf248b7753/wire.before.json) · [after](changes/3f0c89bdf52563cf248b7753/wire.after.json) · [diff](changes/3f0c89bdf52563cf248b7753/wire.diff)
- https://revenuefiles.delaware.gov/docs/bi-wk10.pdf — <https://revenuefiles.delaware.gov/docs/bi-wk10.pdf>
  - HTTP headers and redirects · [before](changes/25d52571c0dd674d09807d36/wire.before.json) · [after](changes/25d52571c0dd674d09807d36/wire.after.json) · [diff](changes/25d52571c0dd674d09807d36/wire.diff)
- https://revenuefiles.delaware.gov/docs/bi-wk12.pdf — <https://revenuefiles.delaware.gov/docs/bi-wk12.pdf>
  - HTTP headers and redirects · [before](changes/3ef349ffdd3e359cf103995c/wire.before.json) · [after](changes/3ef349ffdd3e359cf103995c/wire.after.json) · [diff](changes/3ef349ffdd3e359cf103995c/wire.diff)
- https://revenuefiles.delaware.gov/docs/bi-wk14.pdf — <https://revenuefiles.delaware.gov/docs/bi-wk14.pdf>
  - HTTP headers and redirects · [before](changes/798c0441402d3af2fd9c3191/wire.before.json) · [after](changes/798c0441402d3af2fd9c3191/wire.after.json) · [diff](changes/798c0441402d3af2fd9c3191/wire.diff)
- https://revenuefiles.delaware.gov/docs/bi-wk16.pdf — <https://revenuefiles.delaware.gov/docs/bi-wk16.pdf>
  - HTTP headers and redirects · [before](changes/eb54e2c4984d71509276c4c2/wire.before.json) · [after](changes/eb54e2c4984d71509276c4c2/wire.after.json) · [diff](changes/eb54e2c4984d71509276c4c2/wire.diff)
- https://revenuefiles.delaware.gov/docs/daily.pdf — <https://revenuefiles.delaware.gov/docs/daily.pdf>
  - HTTP headers and redirects · [before](changes/03e4c94d3750321b3d3736a9/wire.before.json) · [after](changes/03e4c94d3750321b3d3736a9/wire.after.json) · [diff](changes/03e4c94d3750321b3d3736a9/wire.diff)
- https://revenuefiles.delaware.gov/docs/daily10.pdf — <https://revenuefiles.delaware.gov/docs/daily10.pdf>
  - HTTP headers and redirects · [before](changes/ed2e309dc1dcbef2737ab2ec/wire.before.json) · [after](changes/ed2e309dc1dcbef2737ab2ec/wire.after.json) · [diff](changes/ed2e309dc1dcbef2737ab2ec/wire.diff)
- https://revenuefiles.delaware.gov/docs/daily12.pdf — <https://revenuefiles.delaware.gov/docs/daily12.pdf>
  - HTTP headers and redirects · [before](changes/300fa2cd961ed622cbb8f112/wire.before.json) · [after](changes/300fa2cd961ed622cbb8f112/wire.after.json) · [diff](changes/300fa2cd961ed622cbb8f112/wire.diff)
- https://revenuefiles.delaware.gov/docs/daily14.pdf — <https://revenuefiles.delaware.gov/docs/daily14.pdf>
  - HTTP headers and redirects · [before](changes/7092c8daebd205d7c051d159/wire.before.json) · [after](changes/7092c8daebd205d7c051d159/wire.after.json) · [diff](changes/7092c8daebd205d7c051d159/wire.diff)
- https://revenuefiles.delaware.gov/docs/daily16.pdf — <https://revenuefiles.delaware.gov/docs/daily16.pdf>
  - HTTP headers and redirects · [before](changes/a993c1b182c590b1e03e9d3a/wire.before.json) · [after](changes/a993c1b182c590b1e03e9d3a/wire.after.json) · [diff](changes/a993c1b182c590b1e03e9d3a/wire.diff)
- https://revenuefiles.delaware.gov/docs/edt\_applic.pdf — <https://revenuefiles.delaware.gov/docs/edt_applic.pdf>
  - HTTP headers and redirects · [before](changes/1cbaf9eb680d80e0137a7329/wire.before.json) · [after](changes/1cbaf9eb680d80e0137a7329/wire.after.json) · [diff](changes/1cbaf9eb680d80e0137a7329/wire.diff)
- https://revenuefiles.delaware.gov/docs/month.pdf — <https://revenuefiles.delaware.gov/docs/month.pdf>
  - HTTP headers and redirects · [before](changes/ca8fdcc0372e15d7f69c16b9/wire.before.json) · [after](changes/ca8fdcc0372e15d7f69c16b9/wire.after.json) · [diff](changes/ca8fdcc0372e15d7f69c16b9/wire.diff)
- https://revenuefiles.delaware.gov/docs/month10.pdf — <https://revenuefiles.delaware.gov/docs/month10.pdf>
  - HTTP headers and redirects · [before](changes/1ef61ed3f29d074ad55e208b/wire.before.json) · [after](changes/1ef61ed3f29d074ad55e208b/wire.after.json) · [diff](changes/1ef61ed3f29d074ad55e208b/wire.diff)
- https://revenuefiles.delaware.gov/docs/month12.pdf — <https://revenuefiles.delaware.gov/docs/month12.pdf>
  - HTTP headers and redirects · [before](changes/93cb459e4da9684e25624bd7/wire.before.json) · [after](changes/93cb459e4da9684e25624bd7/wire.after.json) · [diff](changes/93cb459e4da9684e25624bd7/wire.diff)
- https://revenuefiles.delaware.gov/docs/month14.pdf — <https://revenuefiles.delaware.gov/docs/month14.pdf>
  - HTTP headers and redirects · [before](changes/2237705bde4fe685fa724f87/wire.before.json) · [after](changes/2237705bde4fe685fa724f87/wire.after.json) · [diff](changes/2237705bde4fe685fa724f87/wire.diff)
- https://revenuefiles.delaware.gov/docs/month16.pdf — <https://revenuefiles.delaware.gov/docs/month16.pdf>
  - HTTP headers and redirects · [before](changes/06586099d0dd3ddec65affb9/wire.before.json) · [after](changes/06586099d0dd3ddec65affb9/wire.after.json) · [diff](changes/06586099d0dd3ddec65affb9/wire.diff)
- https://revenuefiles.delaware.gov/docs/semi-mth.pdf — <https://revenuefiles.delaware.gov/docs/semi-mth.pdf>
  - HTTP headers and redirects · [before](changes/7c3600bfeb1445d982b36831/wire.before.json) · [after](changes/7c3600bfeb1445d982b36831/wire.after.json) · [diff](changes/7c3600bfeb1445d982b36831/wire.diff)
- https://revenuefiles.delaware.gov/docs/semi-mth10.pdf — <https://revenuefiles.delaware.gov/docs/semi-mth10.pdf>
  - HTTP headers and redirects · [before](changes/f02dfadb6348fb8627dc1655/wire.before.json) · [after](changes/f02dfadb6348fb8627dc1655/wire.after.json) · [diff](changes/f02dfadb6348fb8627dc1655/wire.diff)
- https://revenuefiles.delaware.gov/docs/semi-mth12.pdf — <https://revenuefiles.delaware.gov/docs/semi-mth12.pdf>
  - HTTP headers and redirects · [before](changes/c1dff33078456ce32a2935b1/wire.before.json) · [after](changes/c1dff33078456ce32a2935b1/wire.after.json) · [diff](changes/c1dff33078456ce32a2935b1/wire.diff)
- https://revenuefiles.delaware.gov/docs/semi-mth14.pdf — <https://revenuefiles.delaware.gov/docs/semi-mth14.pdf>
  - HTTP headers and redirects · [before](changes/c7997657746ad5d67a80c45a/wire.before.json) · [after](changes/c7997657746ad5d67a80c45a/wire.after.json) · [diff](changes/c7997657746ad5d67a80c45a/wire.diff)
- https://revenuefiles.delaware.gov/docs/semi-mth16.pdf — <https://revenuefiles.delaware.gov/docs/semi-mth16.pdf>
  - HTTP headers and redirects · [before](changes/a51f162817bcd80233a10fb0/wire.before.json) · [after](changes/a51f162817bcd80233a10fb0/wire.after.json) · [diff](changes/a51f162817bcd80233a10fb0/wire.diff)
- https://revenuefiles.delaware.gov/docs/weekly.pdf — <https://revenuefiles.delaware.gov/docs/weekly.pdf>
  - HTTP headers and redirects · [before](changes/43eb8d71f27dfb47b32e3ac5/wire.before.json) · [after](changes/43eb8d71f27dfb47b32e3ac5/wire.after.json) · [diff](changes/43eb8d71f27dfb47b32e3ac5/wire.diff)
- https://revenuefiles.delaware.gov/docs/weekly10.pdf — <https://revenuefiles.delaware.gov/docs/weekly10.pdf>
  - HTTP headers and redirects · [before](changes/a2ef24b6c7f1cbf49aa66569/wire.before.json) · [after](changes/a2ef24b6c7f1cbf49aa66569/wire.after.json) · [diff](changes/a2ef24b6c7f1cbf49aa66569/wire.diff)
- https://revenuefiles.delaware.gov/docs/weekly12.pdf — <https://revenuefiles.delaware.gov/docs/weekly12.pdf>
  - HTTP headers and redirects · [before](changes/0218e4f3b5af8c29785fe6e0/wire.before.json) · [after](changes/0218e4f3b5af8c29785fe6e0/wire.after.json) · [diff](changes/0218e4f3b5af8c29785fe6e0/wire.diff)
- https://revenuefiles.delaware.gov/docs/weekly14.pdf — <https://revenuefiles.delaware.gov/docs/weekly14.pdf>
  - HTTP headers and redirects · [before](changes/8804aeed9e0e5d85cdb0d614/wire.before.json) · [after](changes/8804aeed9e0e5d85cdb0d614/wire.after.json) · [diff](changes/8804aeed9e0e5d85cdb0d614/wire.diff)
- https://revenuefiles.delaware.gov/docs/weekly16.pdf — <https://revenuefiles.delaware.gov/docs/weekly16.pdf>
  - HTTP headers and redirects · [before](changes/6819ee594273ed13308a816a/wire.before.json) · [after](changes/6819ee594273ed13308a816a/wire.after.json) · [diff](changes/6819ee594273ed13308a816a/wire.diff)
- Ohio Department of Taxation school district Finder — <https://tax.ohio.gov/business/ohio-business-taxes/online-services/thefinderschooldistrict>
  - raw response · [before](changes/040578785b174667fd70a9dd/body.before.bin) · [after](changes/040578785b174667fd70a9dd/body.after.bin) · [diff](changes/040578785b174667fd70a9dd/body.diff)
  - rendered HTML · [before](changes/040578785b174667fd70a9dd/dom.before.html) · [after](changes/040578785b174667fd70a9dd/dom.after.html) · [diff](changes/040578785b174667fd70a9dd/dom.diff)
  - computed styles and layout · [before](changes/040578785b174667fd70a9dd/styles.before.json) · [after](changes/040578785b174667fd70a9dd/styles.after.json) · [diff](changes/040578785b174667fd70a9dd/styles.diff)
  - loaded resources · [before](changes/040578785b174667fd70a9dd/assets.before.json) · [after](changes/040578785b174667fd70a9dd/assets.after.json) · [diff](changes/040578785b174667fd70a9dd/assets.diff)
  - HTTP headers and redirects · [before](changes/040578785b174667fd70a9dd/wire.before.json) · [after](changes/040578785b174667fd70a9dd/wire.after.json) · [diff](changes/040578785b174667fd70a9dd/wire.diff)
- https://web.sos.ky.gov/Forms/OccupationalTax/Form OL-S Single District.pdf — <https://web.sos.ky.gov/Forms/OccupationalTax/Form OL-S Single District.pdf>
  - HTTP headers and redirects · [before](changes/498b807614a10132339a5d67/wire.before.json) · [after](changes/498b807614a10132339a5d67/wire.after.json) · [diff](changes/498b807614a10132339a5d67/wire.diff)
- https://web.sos.ky.gov/Forms/OccupationalTax/OL-D Dual District.pdf — <https://web.sos.ky.gov/Forms/OccupationalTax/OL-D Dual District.pdf>
  - HTTP headers and redirects · [before](changes/0ecb7726aae4bee5b21ebdd1/wire.before.json) · [after](changes/0ecb7726aae4bee5b21ebdd1/wire.after.json) · [diff](changes/0ecb7726aae4bee5b21ebdd1/wire.diff)
- https://web.sos.ky.gov/Forms/OccupationalTax/OL-D Instructions.pdf — <https://web.sos.ky.gov/Forms/OccupationalTax/OL-D Instructions.pdf>
  - HTTP headers and redirects · [before](changes/742167578d5ede90114b758d/wire.before.json) · [after](changes/742167578d5ede90114b758d/wire.after.json) · [diff](changes/742167578d5ede90114b758d/wire.diff)
- https://web.sos.ky.gov/Forms/OccupationalTax/OL-S Single Tax District Instructions.docx — <https://web.sos.ky.gov/Forms/OccupationalTax/OL-S Single Tax District Instructions.docx>
  - HTTP headers and redirects · [before](changes/ef395ada8e8f69b49cb5afa9/wire.before.json) · [after](changes/ef395ada8e8f69b49cb5afa9/wire.after.json) · [diff](changes/ef395ada8e8f69b49cb5afa9/wire.diff)
- Kentucky Secretary of State occupational tax district forms — <https://web.sos.ky.gov/occupationaltax/>
  - computed styles and layout · [before](changes/75aecadee6d1386be6aca05a/styles.before.json) · [after](changes/75aecadee6d1386be6aca05a/styles.after.json) · [diff](changes/75aecadee6d1386be6aca05a/styles.diff)
  - loaded resources · [before](changes/75aecadee6d1386be6aca05a/assets.before.json) · [after](changes/75aecadee6d1386be6aca05a/assets.after.json) · [diff](changes/75aecadee6d1386be6aca05a/assets.diff)
  - HTTP headers and redirects · [before](changes/75aecadee6d1386be6aca05a/wire.before.json) · [after](changes/75aecadee6d1386be6aca05a/wire.after.json) · [diff](changes/75aecadee6d1386be6aca05a/wire.diff)
- U.S. Department of Labor CCPA wage garnishment limits — <https://www.dol.gov/agencies/whd/fact-sheets/30-cppa>
  - raw response · [before](changes/e844289d5ba53ff94eda5dc5/body.before.bin) · [after](changes/e844289d5ba53ff94eda5dc5/body.after.bin) · [diff](changes/e844289d5ba53ff94eda5dc5/body.diff)
  - rendered HTML · [before](changes/e844289d5ba53ff94eda5dc5/dom.before.html) · [after](changes/e844289d5ba53ff94eda5dc5/dom.after.html) · [diff](changes/e844289d5ba53ff94eda5dc5/dom.diff)
  - computed styles and layout · [before](changes/e844289d5ba53ff94eda5dc5/styles.before.json) · [after](changes/e844289d5ba53ff94eda5dc5/styles.after.json) · [diff](changes/e844289d5ba53ff94eda5dc5/styles.diff)
  - loaded resources · [before](changes/e844289d5ba53ff94eda5dc5/assets.before.json) · [after](changes/e844289d5ba53ff94eda5dc5/assets.after.json) · [diff](changes/e844289d5ba53ff94eda5dc5/assets.diff)
  - HTTP headers and redirects · [before](changes/e844289d5ba53ff94eda5dc5/wire.before.json) · [after](changes/e844289d5ba53ff94eda5dc5/wire.after.json) · [diff](changes/e844289d5ba53ff94eda5dc5/wire.diff)
- U.S. Department of Labor federal minimum wage — <https://www.dol.gov/agencies/whd/minimum-wage>
  - raw response · [before](changes/4c054bf0da7a990c87911ea7/body.before.bin) · [after](changes/4c054bf0da7a990c87911ea7/body.after.bin) · [diff](changes/4c054bf0da7a990c87911ea7/body.diff)
  - rendered HTML · [before](changes/4c054bf0da7a990c87911ea7/dom.before.html) · [after](changes/4c054bf0da7a990c87911ea7/dom.after.html) · [diff](changes/4c054bf0da7a990c87911ea7/dom.diff)
  - computed styles and layout · [before](changes/4c054bf0da7a990c87911ea7/styles.before.json) · [after](changes/4c054bf0da7a990c87911ea7/styles.after.json) · [diff](changes/4c054bf0da7a990c87911ea7/styles.diff)
  - loaded resources · [before](changes/4c054bf0da7a990c87911ea7/assets.before.json) · [after](changes/4c054bf0da7a990c87911ea7/assets.after.json) · [diff](changes/4c054bf0da7a990c87911ea7/assets.diff)
  - HTTP headers and redirects · [before](changes/4c054bf0da7a990c87911ea7/wire.before.json) · [after](changes/4c054bf0da7a990c87911ea7/wire.after.json) · [diff](changes/4c054bf0da7a990c87911ea7/wire.diff)
- U.S. Department of Labor minimum wage by state — <https://www.dol.gov/agencies/whd/minimum-wage/state>
  - raw response · [before](changes/7c2bbc5c19ed4e3e516970ef/body.before.bin) · [after](changes/7c2bbc5c19ed4e3e516970ef/body.after.bin) · [diff](changes/7c2bbc5c19ed4e3e516970ef/body.diff)
  - rendered HTML · [before](changes/7c2bbc5c19ed4e3e516970ef/dom.before.html) · [after](changes/7c2bbc5c19ed4e3e516970ef/dom.after.html) · [diff](changes/7c2bbc5c19ed4e3e516970ef/dom.diff)
  - computed styles and layout · [before](changes/7c2bbc5c19ed4e3e516970ef/styles.before.json) · [after](changes/7c2bbc5c19ed4e3e516970ef/styles.after.json) · [diff](changes/7c2bbc5c19ed4e3e516970ef/styles.diff)
  - screenshot · [before](changes/7c2bbc5c19ed4e3e516970ef/screenshot.before.png) · [after](changes/7c2bbc5c19ed4e3e516970ef/screenshot.after.png)
  - loaded resources · [before](changes/7c2bbc5c19ed4e3e516970ef/assets.before.json) · [after](changes/7c2bbc5c19ed4e3e516970ef/assets.after.json) · [diff](changes/7c2bbc5c19ed4e3e516970ef/assets.diff)
  - HTTP headers and redirects · [before](changes/7c2bbc5c19ed4e3e516970ef/wire.before.json) · [after](changes/7c2bbc5c19ed4e3e516970ef/wire.after.json) · [diff](changes/7c2bbc5c19ed4e3e516970ef/wire.diff)
- U.S. Department of Labor tipped minimum wages by state — <https://www.dol.gov/agencies/whd/state/minimum-wage/tipped>
  - raw response · [before](changes/aa84992a014950a84cc98a9c/body.before.bin) · [after](changes/aa84992a014950a84cc98a9c/body.after.bin) · [diff](changes/aa84992a014950a84cc98a9c/body.diff)
  - rendered HTML · [before](changes/aa84992a014950a84cc98a9c/dom.before.html) · [after](changes/aa84992a014950a84cc98a9c/dom.after.html) · [diff](changes/aa84992a014950a84cc98a9c/dom.diff)
  - computed styles and layout · [before](changes/aa84992a014950a84cc98a9c/styles.before.json) · [after](changes/aa84992a014950a84cc98a9c/styles.after.json) · [diff](changes/aa84992a014950a84cc98a9c/styles.diff)
  - screenshot · [before](changes/aa84992a014950a84cc98a9c/screenshot.before.png) · [after](changes/aa84992a014950a84cc98a9c/screenshot.after.png)
  - loaded resources · [before](changes/aa84992a014950a84cc98a9c/assets.before.json) · [after](changes/aa84992a014950a84cc98a9c/assets.after.json) · [diff](changes/aa84992a014950a84cc98a9c/assets.diff)
  - HTTP headers and redirects · [before](changes/aa84992a014950a84cc98a9c/wire.before.json) · [after](changes/aa84992a014950a84cc98a9c/wire.after.json) · [diff](changes/aa84992a014950a84cc98a9c/wire.diff)
- https://www.dol.gov/sites/dolgov/files/WHD/legacy/files/FLSAPosterPolish.pdf — <https://www.dol.gov/sites/dolgov/files/WHD/legacy/files/FLSAPosterPolish.pdf>
  - HTTP headers and redirects · [before](changes/8c6b6e2e55a9b7ceff97005b/wire.before.json) · [after](changes/8c6b6e2e55a9b7ceff97005b/wire.after.json) · [diff](changes/8c6b6e2e55a9b7ceff97005b/wire.diff)
- https://www.dol.gov/sites/dolgov/files/WHD/legacy/files/FLSAPosterRuss.pdf — <https://www.dol.gov/sites/dolgov/files/WHD/legacy/files/FLSAPosterRuss.pdf>
  - HTTP headers and redirects · [before](changes/e91a588f5be1cf3567c9a2a0/wire.before.json) · [after](changes/e91a588f5be1cf3567c9a2a0/wire.after.json) · [diff](changes/e91a588f5be1cf3567c9a2a0/wire.diff)
- https://www.dol.gov/sites/dolgov/files/WHD/legacy/files/FOH\_Ch10.pdf — <https://www.dol.gov/sites/dolgov/files/WHD/legacy/files/FOH_Ch10.pdf>
  - HTTP headers and redirects · [before](changes/6d81582d1736d3bd7678ffcb/wire.before.json) · [after](changes/6d81582d1736d3bd7678ffcb/wire.after.json) · [diff](changes/6d81582d1736d3bd7678ffcb/wire.diff)
- https://www.dol.gov/sites/dolgov/files/WHD/legacy/files/FOH\_Ch11.pdf — <https://www.dol.gov/sites/dolgov/files/WHD/legacy/files/FOH_Ch11.pdf>
  - HTTP headers and redirects · [before](changes/ecdf92217347634350a50a33/wire.before.json) · [after](changes/ecdf92217347634350a50a33/wire.after.json) · [diff](changes/ecdf92217347634350a50a33/wire.diff)
- https://www.dol.gov/sites/dolgov/files/WHD/legacy/files/FOH\_Ch12.pdf — <https://www.dol.gov/sites/dolgov/files/WHD/legacy/files/FOH_Ch12.pdf>
  - HTTP headers and redirects · [before](changes/a9c4473fc0e1db16b61e2a4a/wire.before.json) · [after](changes/a9c4473fc0e1db16b61e2a4a/wire.after.json) · [diff](changes/a9c4473fc0e1db16b61e2a4a/wire.diff)
- https://www.dol.gov/sites/dolgov/files/WHD/legacy/files/FOH\_Ch21.pdf — <https://www.dol.gov/sites/dolgov/files/WHD/legacy/files/FOH_Ch21.pdf>
  - HTTP headers and redirects · [before](changes/7c442410952c2e061072dafb/wire.before.json) · [after](changes/7c442410952c2e061072dafb/wire.after.json) · [diff](changes/7c442410952c2e061072dafb/wire.diff)
- https://www.dol.gov/sites/dolgov/files/WHD/legacy/files/FOH\_Ch23.pdf — <https://www.dol.gov/sites/dolgov/files/WHD/legacy/files/FOH_Ch23.pdf>
  - HTTP headers and redirects · [before](changes/a1983e65b3e569652a94c54d/wire.before.json) · [after](changes/a1983e65b3e569652a94c54d/wire.after.json) · [diff](changes/a1983e65b3e569652a94c54d/wire.diff)
- https://www.dol.gov/sites/dolgov/files/WHD/legacy/files/FOH\_Ch25.pdf — <https://www.dol.gov/sites/dolgov/files/WHD/legacy/files/FOH_Ch25.pdf>
  - HTTP headers and redirects · [before](changes/d42f03f294efc55795cd6c99/wire.before.json) · [after](changes/d42f03f294efc55795cd6c99/wire.after.json) · [diff](changes/d42f03f294efc55795cd6c99/wire.diff)
- https://www.dol.gov/sites/dolgov/files/WHD/legacy/files/FOH\_Ch30.pdf — <https://www.dol.gov/sites/dolgov/files/WHD/legacy/files/FOH_Ch30.pdf>
  - HTTP headers and redirects · [before](changes/ee8af17001ac6cde73ae2172/wire.before.json) · [after](changes/ee8af17001ac6cde73ae2172/wire.after.json) · [diff](changes/ee8af17001ac6cde73ae2172/wire.diff)
- https://www.dol.gov/sites/dolgov/files/WHD/legacy/files/FOH\_Ch31.pdf — <https://www.dol.gov/sites/dolgov/files/WHD/legacy/files/FOH_Ch31.pdf>
  - HTTP headers and redirects · [before](changes/d3575568fec40cc04bed35a3/wire.before.json) · [after](changes/d3575568fec40cc04bed35a3/wire.after.json) · [diff](changes/d3575568fec40cc04bed35a3/wire.diff)
- https://www.dol.gov/sites/dolgov/files/WHD/legacy/files/MinWageHmong.pdf — <https://www.dol.gov/sites/dolgov/files/WHD/legacy/files/MinWageHmong.pdf>
  - HTTP headers and redirects · [before](changes/24ad9a2cac234b0711d77468/wire.before.json) · [after](changes/24ad9a2cac234b0711d77468/wire.after.json) · [diff](changes/24ad9a2cac234b0711d77468/wire.diff)
- https://www.dol.gov/sites/dolgov/files/WHD/legacy/files/minwageHait.pdf — <https://www.dol.gov/sites/dolgov/files/WHD/legacy/files/minwageHait.pdf>
  - HTTP headers and redirects · [before](changes/3c9673a4d16b3d90956e480b/wire.before.json) · [after](changes/3c9673a4d16b3d90956e480b/wire.after.json) · [diff](changes/3c9673a4d16b3d90956e480b/wire.diff)
- https://www.dol.gov/sites/dolgov/files/WHD/legacy/files/minwageKorean.pdf — <https://www.dol.gov/sites/dolgov/files/WHD/legacy/files/minwageKorean.pdf>
  - HTTP headers and redirects · [before](changes/9f1f50a19cc0822dabc3e833/wire.before.json) · [after](changes/9f1f50a19cc0822dabc3e833/wire.after.json) · [diff](changes/9f1f50a19cc0822dabc3e833/wire.diff)
- https://www.dol.gov/sites/dolgov/files/WHD/legacy/files/minwageThai.pdf — <https://www.dol.gov/sites/dolgov/files/WHD/legacy/files/minwageThai.pdf>
  - HTTP headers and redirects · [before](changes/a5da0bc54df310cedc87852e/wire.before.json) · [after](changes/a5da0bc54df310cedc87852e/wire.after.json) · [diff](changes/a5da0bc54df310cedc87852e/wire.diff)
- https://www.dol.gov/sites/dolgov/files/WHD/legacy/files/minwageViet.pdf — <https://www.dol.gov/sites/dolgov/files/WHD/legacy/files/minwageViet.pdf>
  - HTTP headers and redirects · [before](changes/256fc1e0e9a0a43b06e16ec9/wire.before.json) · [after](changes/256fc1e0e9a0a43b06e16ec9/wire.after.json) · [diff](changes/256fc1e0e9a0a43b06e16ec9/wire.diff)
- https://www.dol.gov/sites/dolgov/files/WHD/legacy/files/minwagecn.pdf — <https://www.dol.gov/sites/dolgov/files/WHD/legacy/files/minwagecn.pdf>
  - HTTP headers and redirects · [before](changes/302f2ed5919406dcf1f5d88e/wire.before.json) · [after](changes/302f2ed5919406dcf1f5d88e/wire.after.json) · [diff](changes/302f2ed5919406dcf1f5d88e/wire.diff)
- https://www.gpo.gov/fdsys/pkg/USCODE-2011-title2/pdf/USCODE-2011-title2-chap20-subchapI-sec906.pdf — <https://www.gpo.gov/fdsys/pkg/USCODE-2011-title2/pdf/USCODE-2011-title2-chap20-subchapI-sec906.pdf>
  - HTTP headers and redirects · [before](changes/588232ebc7ba23c62299c248/wire.before.json) · [after](changes/588232ebc7ba23c62299c248/wire.after.json) · [diff](changes/588232ebc7ba23c62299c248/wire.diff)
- Indiana Department of Revenue state and county withholding notice — <https://www.in.gov/dor/files/dn01.pdf?lv=true>
  - HTTP headers and redirects · [before](changes/5d08faf86caca4afd54e5dd8/wire.before.json) · [after](changes/5d08faf86caca4afd54e5dd8/wire.after.json) · [diff](changes/5d08faf86caca4afd54e5dd8/wire.diff)
- IRS backup withholding — <https://www.irs.gov/businesses/small-businesses-self-employed/backup-withholding>
  - raw response · [before](changes/eb3c5cc432c275fa6204472b/body.before.bin) · [after](changes/eb3c5cc432c275fa6204472b/body.after.bin) · [diff](changes/eb3c5cc432c275fa6204472b/body.diff)
  - rendered HTML · [before](changes/eb3c5cc432c275fa6204472b/dom.before.html) · [after](changes/eb3c5cc432c275fa6204472b/dom.after.html) · [diff](changes/eb3c5cc432c275fa6204472b/dom.diff)
  - computed styles and layout · [before](changes/eb3c5cc432c275fa6204472b/styles.before.json) · [after](changes/eb3c5cc432c275fa6204472b/styles.after.json) · [diff](changes/eb3c5cc432c275fa6204472b/styles.diff)
  - loaded resources · [before](changes/eb3c5cc432c275fa6204472b/assets.before.json) · [after](changes/eb3c5cc432c275fa6204472b/assets.after.json) · [diff](changes/eb3c5cc432c275fa6204472b/assets.diff)
  - HTTP headers and redirects · [before](changes/eb3c5cc432c275fa6204472b/wire.before.json) · [after](changes/eb3c5cc432c275fa6204472b/wire.after.json) · [diff](changes/eb3c5cc432c275fa6204472b/wire.diff)
- IRS employment taxes — <https://www.irs.gov/businesses/small-businesses-self-employed/employment-taxes>
  - raw response · [before](changes/1cbf66428bd0282099405c2a/body.before.bin) · [after](changes/1cbf66428bd0282099405c2a/body.after.bin) · [diff](changes/1cbf66428bd0282099405c2a/body.diff)
  - rendered HTML · [before](changes/1cbf66428bd0282099405c2a/dom.before.html) · [after](changes/1cbf66428bd0282099405c2a/dom.after.html) · [diff](changes/1cbf66428bd0282099405c2a/dom.diff)
  - computed styles and layout · [before](changes/1cbf66428bd0282099405c2a/styles.before.json) · [after](changes/1cbf66428bd0282099405c2a/styles.after.json) · [diff](changes/1cbf66428bd0282099405c2a/styles.diff)
  - loaded resources · [before](changes/1cbf66428bd0282099405c2a/assets.before.json) · [after](changes/1cbf66428bd0282099405c2a/assets.after.json) · [diff](changes/1cbf66428bd0282099405c2a/assets.diff)
  - HTTP headers and redirects · [before](changes/1cbf66428bd0282099405c2a/wire.before.json) · [after](changes/1cbf66428bd0282099405c2a/wire.after.json) · [diff](changes/1cbf66428bd0282099405c2a/wire.diff)
- IRS Internal Revenue Bulletin — <https://www.irs.gov/irb>
  - raw response · [before](changes/33aae8c40df044a4b9e1d603/body.before.bin) · [after](changes/33aae8c40df044a4b9e1d603/body.after.bin) · [diff](changes/33aae8c40df044a4b9e1d603/body.diff)
  - rendered HTML · [before](changes/33aae8c40df044a4b9e1d603/dom.before.html) · [after](changes/33aae8c40df044a4b9e1d603/dom.after.html) · [diff](changes/33aae8c40df044a4b9e1d603/dom.diff)
  - computed styles and layout · [before](changes/33aae8c40df044a4b9e1d603/styles.before.json) · [after](changes/33aae8c40df044a4b9e1d603/styles.after.json) · [diff](changes/33aae8c40df044a4b9e1d603/styles.diff)
  - screenshot · [before](changes/33aae8c40df044a4b9e1d603/screenshot.before.png) · [after](changes/33aae8c40df044a4b9e1d603/screenshot.after.png)
  - loaded resources · [before](changes/33aae8c40df044a4b9e1d603/assets.before.json) · [after](changes/33aae8c40df044a4b9e1d603/assets.after.json) · [diff](changes/33aae8c40df044a4b9e1d603/assets.diff)
  - HTTP headers and redirects · [before](changes/33aae8c40df044a4b9e1d603/wire.before.json) · [after](changes/33aae8c40df044a4b9e1d603/wire.after.json) · [diff](changes/33aae8c40df044a4b9e1d603/wire.diff)
- https://www.irs.gov/pub/irs-irbs/irb26-04.pdf — <https://www.irs.gov/pub/irs-irbs/irb26-04.pdf>
  - HTTP headers and redirects · [before](changes/54d93040f300d260711eb1cf/wire.before.json) · [after](changes/54d93040f300d260711eb1cf/wire.after.json) · [diff](changes/54d93040f300d260711eb1cf/wire.diff)
- https://www.irs.gov/pub/irs-irbs/irb26-05.pdf — <https://www.irs.gov/pub/irs-irbs/irb26-05.pdf>
  - HTTP headers and redirects · [before](changes/2619d1be1b82f25500775e2f/wire.before.json) · [after](changes/2619d1be1b82f25500775e2f/wire.after.json) · [diff](changes/2619d1be1b82f25500775e2f/wire.diff)
- https://www.irs.gov/pub/irs-irbs/irb26-06.pdf — <https://www.irs.gov/pub/irs-irbs/irb26-06.pdf>
  - HTTP headers and redirects · [before](changes/7a4330de3cb28c7bd9930f94/wire.before.json) · [after](changes/7a4330de3cb28c7bd9930f94/wire.after.json) · [diff](changes/7a4330de3cb28c7bd9930f94/wire.diff)
- https://www.irs.gov/pub/irs-irbs/irb26-07.pdf — <https://www.irs.gov/pub/irs-irbs/irb26-07.pdf>
  - HTTP headers and redirects · [before](changes/6f9516b86c5fb20570df87be/wire.before.json) · [after](changes/6f9516b86c5fb20570df87be/wire.after.json) · [diff](changes/6f9516b86c5fb20570df87be/wire.diff)
- https://www.irs.gov/pub/irs-irbs/irb26-08.pdf — <https://www.irs.gov/pub/irs-irbs/irb26-08.pdf>
  - HTTP headers and redirects · [before](changes/4f34adf30cf10dd3c8c7316b/wire.before.json) · [after](changes/4f34adf30cf10dd3c8c7316b/wire.after.json) · [diff](changes/4f34adf30cf10dd3c8c7316b/wire.diff)
- https://www.irs.gov/pub/irs-irbs/irb26-09.pdf — <https://www.irs.gov/pub/irs-irbs/irb26-09.pdf>
  - HTTP headers and redirects · [before](changes/dbd32ead2d7caed431769526/wire.before.json) · [after](changes/dbd32ead2d7caed431769526/wire.after.json) · [diff](changes/dbd32ead2d7caed431769526/wire.diff)
- https://www.irs.gov/pub/irs-irbs/irb26-10.pdf — <https://www.irs.gov/pub/irs-irbs/irb26-10.pdf>
  - HTTP headers and redirects · [before](changes/5e031ca4e433bfebef26b819/wire.before.json) · [after](changes/5e031ca4e433bfebef26b819/wire.after.json) · [diff](changes/5e031ca4e433bfebef26b819/wire.diff)
- https://www.irs.gov/pub/irs-irbs/irb26-11.pdf — <https://www.irs.gov/pub/irs-irbs/irb26-11.pdf>
  - HTTP headers and redirects · [before](changes/431c16330db003d6328d2b71/wire.before.json) · [after](changes/431c16330db003d6328d2b71/wire.after.json) · [diff](changes/431c16330db003d6328d2b71/wire.diff)
- https://www.irs.gov/pub/irs-irbs/irb26-12.pdf — <https://www.irs.gov/pub/irs-irbs/irb26-12.pdf>
  - HTTP headers and redirects · [before](changes/00b4011581a4ef100463484e/wire.before.json) · [after](changes/00b4011581a4ef100463484e/wire.after.json) · [diff](changes/00b4011581a4ef100463484e/wire.diff)
- https://www.irs.gov/pub/irs-irbs/irb26-13.pdf — <https://www.irs.gov/pub/irs-irbs/irb26-13.pdf>
  - HTTP headers and redirects · [before](changes/1f902dc330f3cade0354321e/wire.before.json) · [after](changes/1f902dc330f3cade0354321e/wire.after.json) · [diff](changes/1f902dc330f3cade0354321e/wire.diff)
- https://www.irs.gov/pub/irs-irbs/irb26-14.pdf — <https://www.irs.gov/pub/irs-irbs/irb26-14.pdf>
  - HTTP headers and redirects · [before](changes/b2f6fe1f4302be697b10bb52/wire.before.json) · [after](changes/b2f6fe1f4302be697b10bb52/wire.after.json) · [diff](changes/b2f6fe1f4302be697b10bb52/wire.diff)
- https://www.irs.gov/pub/irs-irbs/irb26-15.pdf — <https://www.irs.gov/pub/irs-irbs/irb26-15.pdf>
  - HTTP headers and redirects · [before](changes/c6d3d214ae60cfd721211374/wire.before.json) · [after](changes/c6d3d214ae60cfd721211374/wire.after.json) · [diff](changes/c6d3d214ae60cfd721211374/wire.diff)
- https://www.irs.gov/pub/irs-irbs/irb26-16.pdf — <https://www.irs.gov/pub/irs-irbs/irb26-16.pdf>
  - HTTP headers and redirects · [before](changes/60af6a56278312bd8de56610/wire.before.json) · [after](changes/60af6a56278312bd8de56610/wire.after.json) · [diff](changes/60af6a56278312bd8de56610/wire.diff)
- https://www.irs.gov/pub/irs-irbs/irb26-17.pdf — <https://www.irs.gov/pub/irs-irbs/irb26-17.pdf>
  - HTTP headers and redirects · [before](changes/4b1d3a8a163467833f99e617/wire.before.json) · [after](changes/4b1d3a8a163467833f99e617/wire.after.json) · [diff](changes/4b1d3a8a163467833f99e617/wire.diff)
- https://www.irs.gov/pub/irs-irbs/irb26-18.pdf — <https://www.irs.gov/pub/irs-irbs/irb26-18.pdf>
  - HTTP headers and redirects · [before](changes/4f901b88b949cce1ea1cbf30/wire.before.json) · [after](changes/4f901b88b949cce1ea1cbf30/wire.after.json) · [diff](changes/4f901b88b949cce1ea1cbf30/wire.diff)
- https://www.irs.gov/pub/irs-irbs/irb26-19.pdf — <https://www.irs.gov/pub/irs-irbs/irb26-19.pdf>
  - HTTP headers and redirects · [before](changes/cc4473d1f062ec26d1636874/wire.before.json) · [after](changes/cc4473d1f062ec26d1636874/wire.after.json) · [diff](changes/cc4473d1f062ec26d1636874/wire.diff)
- https://www.irs.gov/pub/irs-irbs/irb26-20.pdf — <https://www.irs.gov/pub/irs-irbs/irb26-20.pdf>
  - HTTP headers and redirects · [before](changes/4ef0765a38e81f767d2f1acd/wire.before.json) · [after](changes/4ef0765a38e81f767d2f1acd/wire.after.json) · [diff](changes/4ef0765a38e81f767d2f1acd/wire.diff)
- https://www.irs.gov/pub/irs-irbs/irb26-21.pdf — <https://www.irs.gov/pub/irs-irbs/irb26-21.pdf>
  - HTTP headers and redirects · [before](changes/09f996805bf66f592610475b/wire.before.json) · [after](changes/09f996805bf66f592610475b/wire.after.json) · [diff](changes/09f996805bf66f592610475b/wire.diff)
- https://www.irs.gov/pub/irs-irbs/irb26-22.pdf — <https://www.irs.gov/pub/irs-irbs/irb26-22.pdf>
  - HTTP headers and redirects · [before](changes/c23eebd6c82bba9fd04f8e25/wire.before.json) · [after](changes/c23eebd6c82bba9fd04f8e25/wire.after.json) · [diff](changes/c23eebd6c82bba9fd04f8e25/wire.diff)
- https://www.irs.gov/pub/irs-irbs/irb26-23.pdf — <https://www.irs.gov/pub/irs-irbs/irb26-23.pdf>
  - HTTP headers and redirects · [before](changes/39f8b2329c87ba9b551c01cd/wire.before.json) · [after](changes/39f8b2329c87ba9b551c01cd/wire.after.json) · [diff](changes/39f8b2329c87ba9b551c01cd/wire.diff)
- https://www.irs.gov/pub/irs-irbs/irb26-24.pdf — <https://www.irs.gov/pub/irs-irbs/irb26-24.pdf>
  - HTTP headers and redirects · [before](changes/38ff63886b717d94b3db095f/wire.before.json) · [after](changes/38ff63886b717d94b3db095f/wire.after.json) · [diff](changes/38ff63886b717d94b3db095f/wire.diff)
- https://www.irs.gov/pub/irs-irbs/irb26-25.pdf — <https://www.irs.gov/pub/irs-irbs/irb26-25.pdf>
  - HTTP headers and redirects · [before](changes/78e7de07ad53f97100747219/wire.before.json) · [after](changes/78e7de07ad53f97100747219/wire.after.json) · [diff](changes/78e7de07ad53f97100747219/wire.diff)
- https://www.irs.gov/pub/irs-irbs/irb26-26.pdf — <https://www.irs.gov/pub/irs-irbs/irb26-26.pdf>
  - HTTP headers and redirects · [before](changes/562656389168f90f840d112b/wire.before.json) · [after](changes/562656389168f90f840d112b/wire.after.json) · [diff](changes/562656389168f90f840d112b/wire.diff)
- https://www.irs.gov/pub/irs-irbs/irb26-27.pdf — <https://www.irs.gov/pub/irs-irbs/irb26-27.pdf>
  - HTTP headers and redirects · [before](changes/1919b20fb2991a75d1a8f768/wire.before.json) · [after](changes/1919b20fb2991a75d1a8f768/wire.after.json) · [diff](changes/1919b20fb2991a75d1a8f768/wire.diff)
- https://www.irs.gov/pub/irs-irbs/irb26-28.pdf — <https://www.irs.gov/pub/irs-irbs/irb26-28.pdf>
  - HTTP headers and redirects · [before](changes/048790519ce80769ad8f40a7/wire.before.json) · [after](changes/048790519ce80769ad8f40a7/wire.after.json) · [diff](changes/048790519ce80769ad8f40a7/wire.diff)
- https://www.irs.gov/pub/irs-irbs/irb26-29.pdf — <https://www.irs.gov/pub/irs-irbs/irb26-29.pdf>
  - HTTP headers and redirects · [before](changes/e64b2b61ab9eb609b6ddb7a0/wire.before.json) · [after](changes/e64b2b61ab9eb609b6ddb7a0/wire.after.json) · [diff](changes/e64b2b61ab9eb609b6ddb7a0/wire.diff)
- https://www.irs.gov/pub/irs-irbs/irb26-30.pdf — <https://www.irs.gov/pub/irs-irbs/irb26-30.pdf>
  - HTTP headers and redirects · [before](changes/edd6dc10e32d373d3bba4d99/wire.before.json) · [after](changes/edd6dc10e32d373d3bba4d99/wire.after.json) · [diff](changes/edd6dc10e32d373d3bba4d99/wire.diff)
- https://www.irs.gov/pub/irs-irbs/irb26-31.pdf — <https://www.irs.gov/pub/irs-irbs/irb26-31.pdf>
  - HTTP headers and redirects · [before](changes/fbd1188042f37bfd945cc5b3/wire.before.json) · [after](changes/fbd1188042f37bfd945cc5b3/wire.after.json) · [diff](changes/fbd1188042f37bfd945cc5b3/wire.diff)
- https://www.irs.gov/pub/irs-irbs/irb26-32.pdf — <https://www.irs.gov/pub/irs-irbs/irb26-32.pdf>
  - HTTP headers and redirects · [before](changes/0ecfda4070f57df6d7260c1b/wire.before.json) · [after](changes/0ecfda4070f57df6d7260c1b/wire.after.json) · [diff](changes/0ecfda4070f57df6d7260c1b/wire.diff)
- https://www.irs.gov/pub/irs-irbs/irb26-33.pdf — <https://www.irs.gov/pub/irs-irbs/irb26-33.pdf>
  - HTTP headers and redirects · [before](changes/457e80478e614843f90337cf/wire.before.json) · [after](changes/457e80478e614843f90337cf/wire.after.json) · [diff](changes/457e80478e614843f90337cf/wire.diff)
- https://www.irs.gov/pub/irs-irbs/irb26-34.pdf — <https://www.irs.gov/pub/irs-irbs/irb26-34.pdf>
  - HTTP headers and redirects · [before](changes/2e844beb65e5a35fb76b84eb/wire.before.json) · [after](changes/2e844beb65e5a35fb76b84eb/wire.after.json) · [diff](changes/2e844beb65e5a35fb76b84eb/wire.diff)
- https://www.irs.gov/pub/irs-irbs/irb26-35.pdf — <https://www.irs.gov/pub/irs-irbs/irb26-35.pdf>
  - HTTP headers and redirects · [before](changes/507f6a9233d305b774e4111d/wire.before.json) · [after](changes/507f6a9233d305b774e4111d/wire.after.json) · [diff](changes/507f6a9233d305b774e4111d/wire.diff)
- https://www.irs.gov/pub/irs-irbs/irb26-36.pdf — <https://www.irs.gov/pub/irs-irbs/irb26-36.pdf>
  - HTTP headers and redirects · [before](changes/bc241185ff4b16342e770c6e/wire.before.json) · [after](changes/bc241185ff4b16342e770c6e/wire.after.json) · [diff](changes/bc241185ff4b16342e770c6e/wire.diff)
- https://www.irs.gov/pub/irs-irbs/irb26-37.pdf — <https://www.irs.gov/pub/irs-irbs/irb26-37.pdf>
  - HTTP headers and redirects · [before](changes/b5171daa2a15f5382ee79c69/wire.before.json) · [after](changes/b5171daa2a15f5382ee79c69/wire.after.json) · [diff](changes/b5171daa2a15f5382ee79c69/wire.diff)
- https://www.irs.gov/pub/irs-irbs/irb26-38.pdf — <https://www.irs.gov/pub/irs-irbs/irb26-38.pdf>
  - HTTP headers and redirects · [before](changes/8cf80c021be1f68b60d09bc4/wire.before.json) · [after](changes/8cf80c021be1f68b60d09bc4/wire.after.json) · [diff](changes/8cf80c021be1f68b60d09bc4/wire.diff)
- https://www.irs.gov/pub/irs-irbs/irb26-39.pdf — <https://www.irs.gov/pub/irs-irbs/irb26-39.pdf>
  - HTTP headers and redirects · [before](changes/32ffe17148a2206cdcaf6cbc/wire.before.json) · [after](changes/32ffe17148a2206cdcaf6cbc/wire.after.json) · [diff](changes/32ffe17148a2206cdcaf6cbc/wire.diff)
- https://www.irs.gov/pub/irs-irbs/irb26-40.pdf — <https://www.irs.gov/pub/irs-irbs/irb26-40.pdf>
  - HTTP headers and redirects · [before](changes/6b7ddc36c74ebad97ffff0fa/wire.before.json) · [after](changes/6b7ddc36c74ebad97ffff0fa/wire.after.json) · [diff](changes/6b7ddc36c74ebad97ffff0fa/wire.diff)
- https://www.irs.gov/pub/irs-irbs/irb26-41.pdf — <https://www.irs.gov/pub/irs-irbs/irb26-41.pdf>
  - HTTP headers and redirects · [before](changes/03a39439574beb106f555aed/wire.before.json) · [after](changes/03a39439574beb106f555aed/wire.after.json) · [diff](changes/03a39439574beb106f555aed/wire.diff)
- https://www.irs.gov/pub/irs-irbs/irb26-42.pdf — <https://www.irs.gov/pub/irs-irbs/irb26-42.pdf>
  - HTTP headers and redirects · [before](changes/137f264f78a0c8b7794af33e/wire.before.json) · [after](changes/137f264f78a0c8b7794af33e/wire.after.json) · [diff](changes/137f264f78a0c8b7794af33e/wire.diff)
- https://www.irs.gov/pub/irs-irbs/irb26-43.pdf — <https://www.irs.gov/pub/irs-irbs/irb26-43.pdf>
  - HTTP headers and redirects · [before](changes/c00bf72a13c644312b286541/wire.before.json) · [after](changes/c00bf72a13c644312b286541/wire.after.json) · [diff](changes/c00bf72a13c644312b286541/wire.diff)
- https://www.irs.gov/pub/irs-irbs/irb26-44.pdf — <https://www.irs.gov/pub/irs-irbs/irb26-44.pdf>
  - HTTP headers and redirects · [before](changes/8e954853787b70585f68027e/wire.before.json) · [after](changes/8e954853787b70585f68027e/wire.after.json) · [diff](changes/8e954853787b70585f68027e/wire.diff)
- https://www.irs.gov/pub/irs-irbs/irb26-45.pdf — <https://www.irs.gov/pub/irs-irbs/irb26-45.pdf>
  - HTTP headers and redirects · [before](changes/a0612fff9366289f8b6e3445/wire.before.json) · [after](changes/a0612fff9366289f8b6e3445/wire.after.json) · [diff](changes/a0612fff9366289f8b6e3445/wire.diff)
- https://www.irs.gov/pub/irs-irbs/irb26-46.pdf — <https://www.irs.gov/pub/irs-irbs/irb26-46.pdf>
  - HTTP headers and redirects · [before](changes/959bdcc6637f5097f57715da/wire.before.json) · [after](changes/959bdcc6637f5097f57715da/wire.after.json) · [diff](changes/959bdcc6637f5097f57715da/wire.diff)
- https://www.irs.gov/pub/irs-irbs/irb26-47.pdf — <https://www.irs.gov/pub/irs-irbs/irb26-47.pdf>
  - HTTP headers and redirects · [before](changes/cc49c784780452c949ea6ecc/wire.before.json) · [after](changes/cc49c784780452c949ea6ecc/wire.after.json) · [diff](changes/cc49c784780452c949ea6ecc/wire.diff)
- https://www.irs.gov/pub/irs-irbs/irb26-48.pdf — <https://www.irs.gov/pub/irs-irbs/irb26-48.pdf>
  - HTTP headers and redirects · [before](changes/a789be013a3fe633ca197fd9/wire.before.json) · [after](changes/a789be013a3fe633ca197fd9/wire.after.json) · [diff](changes/a789be013a3fe633ca197fd9/wire.diff)
- https://www.irs.gov/pub/irs-irbs/irb26-49.pdf — <https://www.irs.gov/pub/irs-irbs/irb26-49.pdf>
  - HTTP headers and redirects · [before](changes/4850b19ce1d3fcdffc9471d4/wire.before.json) · [after](changes/4850b19ce1d3fcdffc9471d4/wire.after.json) · [diff](changes/4850b19ce1d3fcdffc9471d4/wire.diff)
- https://www.irs.gov/pub/irs-irbs/irb26-50.pdf — <https://www.irs.gov/pub/irs-irbs/irb26-50.pdf>
  - HTTP headers and redirects · [before](changes/8cf4ceedaf36b2fc4461cf10/wire.before.json) · [after](changes/8cf4ceedaf36b2fc4461cf10/wire.after.json) · [diff](changes/8cf4ceedaf36b2fc4461cf10/wire.diff)
- https://www.irs.gov/pub/irs-irbs/irb26-51.pdf — <https://www.irs.gov/pub/irs-irbs/irb26-51.pdf>
  - HTTP headers and redirects · [before](changes/71e8bc655cceaa1bc83c2670/wire.before.json) · [after](changes/71e8bc655cceaa1bc83c2670/wire.after.json) · [diff](changes/71e8bc655cceaa1bc83c2670/wire.diff)
- https://www.irs.gov/pub/irs-irbs/irb26-52.pdf — <https://www.irs.gov/pub/irs-irbs/irb26-52.pdf>
  - HTTP headers and redirects · [before](changes/a229cb304126288ec13195ae/wire.before.json) · [after](changes/a229cb304126288ec13195ae/wire.after.json) · [diff](changes/a229cb304126288ec13195ae/wire.diff)
- https://www.irs.gov/pub/irs-irbs/irb27-01.pdf — <https://www.irs.gov/pub/irs-irbs/irb27-01.pdf>
  - HTTP headers and redirects · [before](changes/6a50f002d28039bd91b3b89a/wire.before.json) · [after](changes/6a50f002d28039bd91b3b89a/wire.after.json) · [diff](changes/6a50f002d28039bd91b3b89a/wire.diff)
- https://www.irs.gov/pub/irs-pdf/f940sa.pdf — <https://www.irs.gov/pub/irs-pdf/f940sa.pdf>
  - HTTP headers and redirects · [before](changes/ed9e837b31b2fb5f8ca8a212/wire.before.json) · [after](changes/ed9e837b31b2fb5f8ca8a212/wire.after.json) · [diff](changes/ed9e837b31b2fb5f8ca8a212/wire.diff)
- https://www.irs.gov/pub/irs-pdf/fw9.pdf — <https://www.irs.gov/pub/irs-pdf/fw9.pdf>
  - HTTP headers and redirects · [before](changes/60084aa5127e297e8b972cbe/wire.before.json) · [after](changes/60084aa5127e297e8b972cbe/wire.after.json) · [diff](changes/60084aa5127e297e8b972cbe/wire.diff)
- https://www.irs.gov/pub/irs-pdf/i940.pdf — <https://www.irs.gov/pub/irs-pdf/i940.pdf>
  - HTTP headers and redirects · [before](changes/a226ae2e45c192db8350a7c5/wire.before.json) · [after](changes/a226ae2e45c192db8350a7c5/wire.after.json) · [diff](changes/a226ae2e45c192db8350a7c5/wire.diff)
- https://www.irs.gov/pub/irs-pdf/p1335.pdf — <https://www.irs.gov/pub/irs-pdf/p1335.pdf>
  - HTTP headers and redirects · [before](changes/51995ed388bd430db49ea997/wire.before.json) · [after](changes/51995ed388bd430db49ea997/wire.after.json) · [diff](changes/51995ed388bd430db49ea997/wire.diff)
- IRS levy exempt amount tables — <https://www.irs.gov/pub/irs-pdf/p1494.pdf>
  - HTTP headers and redirects · [before](changes/dcd80541451e917ba0877575/wire.before.json) · [after](changes/dcd80541451e917ba0877575/wire.after.json) · [diff](changes/dcd80541451e917ba0877575/wire.diff)
- IRS Publication 15 employer's tax guide — <https://www.irs.gov/pub/irs-pdf/p15.pdf>
  - HTTP headers and redirects · [before](changes/015b7c4cc3bc409c9ffe08d4/wire.before.json) · [after](changes/015b7c4cc3bc409c9ffe08d4/wire.after.json) · [diff](changes/015b7c4cc3bc409c9ffe08d4/wire.diff)
- IRS Publication 15-T federal income tax withholding methods — <https://www.irs.gov/pub/irs-pdf/p15t.pdf>
  - HTTP headers and redirects · [before](changes/2279f3b22b70db463b7dc755/wire.before.json) · [after](changes/2279f3b22b70db463b7dc755/wire.after.json) · [diff](changes/2279f3b22b70db463b7dc755/wire.diff)
- https://www.irs.gov/pub/irs-pdf/p966.pdf — <https://www.irs.gov/pub/irs-pdf/p966.pdf>
  - HTTP headers and redirects · [before](changes/ac8f0eefc007890d0b572b17/wire.before.json) · [after](changes/ac8f0eefc007890d0b572b17/wire.after.json) · [diff](changes/ac8f0eefc007890d0b572b17/wire.diff)
- IRS Topic 751 Social Security and Medicare withholding rates — <https://www.irs.gov/taxtopics/tc751>
  - raw response · [before](changes/e2ca6ed630645386527c884a/body.before.bin) · [after](changes/e2ca6ed630645386527c884a/body.after.bin) · [diff](changes/e2ca6ed630645386527c884a/body.diff)
  - rendered HTML · [before](changes/e2ca6ed630645386527c884a/dom.before.html) · [after](changes/e2ca6ed630645386527c884a/dom.after.html) · [diff](changes/e2ca6ed630645386527c884a/dom.diff)
  - computed styles and layout · [before](changes/e2ca6ed630645386527c884a/styles.before.json) · [after](changes/e2ca6ed630645386527c884a/styles.after.json) · [diff](changes/e2ca6ed630645386527c884a/styles.diff)
  - loaded resources · [before](changes/e2ca6ed630645386527c884a/assets.before.json) · [after](changes/e2ca6ed630645386527c884a/assets.after.json) · [diff](changes/e2ca6ed630645386527c884a/assets.diff)
  - HTTP headers and redirects · [before](changes/e2ca6ed630645386527c884a/wire.before.json) · [after](changes/e2ca6ed630645386527c884a/wire.after.json) · [diff](changes/e2ca6ed630645386527c884a/wire.diff)
- IRS Topic 759 Form 940 and federal unemployment \(FUTA\) tax — <https://www.irs.gov/taxtopics/tc759>
  - raw response · [before](changes/df619b1956383a5a2346feaf/body.before.bin) · [after](changes/df619b1956383a5a2346feaf/body.after.bin) · [diff](changes/df619b1956383a5a2346feaf/body.diff)
  - rendered HTML · [before](changes/df619b1956383a5a2346feaf/dom.before.html) · [after](changes/df619b1956383a5a2346feaf/dom.after.html) · [diff](changes/df619b1956383a5a2346feaf/dom.diff)
  - computed styles and layout · [before](changes/df619b1956383a5a2346feaf/styles.before.json) · [after](changes/df619b1956383a5a2346feaf/styles.after.json) · [diff](changes/df619b1956383a5a2346feaf/styles.diff)
  - screenshot · [before](changes/df619b1956383a5a2346feaf/screenshot.before.png) · [after](changes/df619b1956383a5a2346feaf/screenshot.after.png)
  - loaded resources · [before](changes/df619b1956383a5a2346feaf/assets.before.json) · [after](changes/df619b1956383a5a2346feaf/assets.after.json) · [diff](changes/df619b1956383a5a2346feaf/assets.diff)
  - HTTP headers and redirects · [before](changes/df619b1956383a5a2346feaf/wire.before.json) · [after](changes/df619b1956383a5a2346feaf/wire.after.json) · [diff](changes/df619b1956383a5a2346feaf/wire.diff)
- Kansas pension and retirement distribution withholding: Kansas Dept of Revenue KW-100 Withholding Tax Guide, payer rules and 'Pensions, Annuities and Other Deferred Income' section \(K-4P no longer separate; K-4 used\) — <https://www.ksrevenue.gov/kw100.html>
  - rendered HTML · [before](changes/b129b2521bb8f1e4c075acec/dom.before.html) · [after](changes/b129b2521bb8f1e4c075acec/dom.after.html) · [diff](changes/b129b2521bb8f1e4c075acec/dom.diff)
  - computed styles and layout · [before](changes/b129b2521bb8f1e4c075acec/styles.before.json) · [after](changes/b129b2521bb8f1e4c075acec/styles.after.json)
  - loaded resources · [before](changes/b129b2521bb8f1e4c075acec/assets.before.json) · [after](changes/b129b2521bb8f1e4c075acec/assets.after.json) · [diff](changes/b129b2521bb8f1e4c075acec/assets.diff)
  - HTTP headers and redirects · [before](changes/b129b2521bb8f1e4c075acec/wire.before.json) · [after](changes/b129b2521bb8f1e4c075acec/wire.after.json) · [diff](changes/b129b2521bb8f1e4c075acec/wire.diff)
- https://www.ksrevenue.gov/pdf/K-2MT.pdf — <https://www.ksrevenue.gov/pdf/K-2MT.pdf>
  - HTTP headers and redirects · [before](changes/0c32f9a0301e28b34a3a78df/wire.before.json) · [after](changes/0c32f9a0301e28b34a3a78df/wire.after.json) · [diff](changes/0c32f9a0301e28b34a3a78df/wire.diff)
- https://www.ksrevenue.gov/pdf/K-99CSV.pdf — <https://www.ksrevenue.gov/pdf/K-99CSV.pdf>
  - HTTP headers and redirects · [before](changes/47da2c4338170c38e2c754b2/wire.before.json) · [after](changes/47da2c4338170c38e2c754b2/wire.after.json) · [diff](changes/47da2c4338170c38e2c754b2/wire.diff)
- https://www.ksrevenue.gov/pdf/KW-2CSV.pdf — <https://www.ksrevenue.gov/pdf/KW-2CSV.pdf>
  - HTTP headers and redirects · [before](changes/ab75ce76f7e837b81d6d4a89/wire.before.json) · [after](changes/ab75ce76f7e837b81d6d4a89/wire.after.json) · [diff](changes/ab75ce76f7e837b81d6d4a89/wire.diff)
- https://www.ksrevenue.gov/pdf/cr108.pdf — <https://www.ksrevenue.gov/pdf/cr108.pdf>
  - HTTP headers and redirects · [before](changes/2ea9bf8ee0eadc97eb5c8283/wire.before.json) · [after](changes/2ea9bf8ee0eadc97eb5c8283/wire.after.json) · [diff](changes/2ea9bf8ee0eadc97eb5c8283/wire.diff)
- https://www.ksrevenue.gov/pdf/cr18.pdf — <https://www.ksrevenue.gov/pdf/cr18.pdf>
  - HTTP headers and redirects · [before](changes/4d2b25b6c4bd2a5305c8b386/wire.before.json) · [after](changes/4d2b25b6c4bd2a5305c8b386/wire.after.json) · [diff](changes/4d2b25b6c4bd2a5305c8b386/wire.diff)
- https://www.ksrevenue.gov/pdf/do5.pdf — <https://www.ksrevenue.gov/pdf/do5.pdf>
  - HTTP headers and redirects · [before](changes/fbb841d9d2fe52d531a56aba/wire.before.json) · [after](changes/fbb841d9d2fe52d531a56aba/wire.after.json) · [diff](changes/fbb841d9d2fe52d531a56aba/wire.diff)
- https://www.ksrevenue.gov/pdf/k-4.pdf — <https://www.ksrevenue.gov/pdf/k-4.pdf>
  - HTTP headers and redirects · [before](changes/ad9c14447d96d5ea0f2acf81/wire.before.json) · [after](changes/ad9c14447d96d5ea0f2acf81/wire.after.json) · [diff](changes/ad9c14447d96d5ea0f2acf81/wire.diff)
- https://www.ksrevenue.gov/pdf/kw100.pdf — <https://www.ksrevenue.gov/pdf/kw100.pdf>
  - HTTP headers and redirects · [before](changes/fc250eb3e4076c045451450e/wire.before.json) · [after](changes/fc250eb3e4076c045451450e/wire.after.json) · [diff](changes/fc250eb3e4076c045451450e/wire.diff)
- https://www.ksrevenue.gov/pdf/pub1520.pdf — <https://www.ksrevenue.gov/pdf/pub1520.pdf>
  - HTTP headers and redirects · [before](changes/ede47a0c97f6874789b599cf/wire.before.json) · [after](changes/ede47a0c97f6874789b599cf/wire.after.json) · [diff](changes/ede47a0c97f6874789b599cf/wire.diff)
- https://www.ksrevenue.gov/pdf/pub1527.pdf — <https://www.ksrevenue.gov/pdf/pub1527.pdf>
  - HTTP headers and redirects · [before](changes/be6125a96490c0fb72f55602/wire.before.json) · [after](changes/be6125a96490c0fb72f55602/wire.after.json) · [diff](changes/be6125a96490c0fb72f55602/wire.diff)
- https://www.ksrevenue.gov/pdf/whtables.pdf — <https://www.ksrevenue.gov/pdf/whtables.pdf>
  - HTTP headers and redirects · [before](changes/3321cf5da64572b5dddf2d20/wire.before.json) · [after](changes/3321cf5da64572b5dddf2d20/wire.after.json) · [diff](changes/3321cf5da64572b5dddf2d20/wire.diff)
- https://www.ksrevenue.gov/taxnotices/notice24-08.pdf — <https://www.ksrevenue.gov/taxnotices/notice24-08.pdf>
  - HTTP headers and redirects · [before](changes/f128b525d2b116fe65735328/wire.before.json) · [after](changes/f128b525d2b116fe65735328/wire.after.json) · [diff](changes/f128b525d2b116fe65735328/wire.diff)
- Michigan Treasury city income taxes — <https://www.michigan.gov/taxes/questions/iit/accordion/general/what-cities-impose-an-income-tax>
  - raw response · [before](changes/7140e52d226b97510b6977fb/body.before.bin) · [after](changes/7140e52d226b97510b6977fb/body.after.bin) · [diff](changes/7140e52d226b97510b6977fb/body.diff)
  - rendered HTML · [before](changes/7140e52d226b97510b6977fb/dom.before.html) · [after](changes/7140e52d226b97510b6977fb/dom.after.html) · [diff](changes/7140e52d226b97510b6977fb/dom.diff)
  - computed styles and layout · [before](changes/7140e52d226b97510b6977fb/styles.before.json) · [after](changes/7140e52d226b97510b6977fb/styles.after.json) · [diff](changes/7140e52d226b97510b6977fb/styles.diff)
  - screenshot · [before](changes/7140e52d226b97510b6977fb/screenshot.before.png) · [after](changes/7140e52d226b97510b6977fb/screenshot.after.png)
  - loaded resources · [before](changes/7140e52d226b97510b6977fb/assets.before.json) · [after](changes/7140e52d226b97510b6977fb/assets.after.json) · [diff](changes/7140e52d226b97510b6977fb/assets.diff)
  - HTTP headers and redirects · [before](changes/7140e52d226b97510b6977fb/wire.before.json) · [after](changes/7140e52d226b97510b6977fb/wire.after.json) · [diff](changes/7140e52d226b97510b6977fb/wire.diff)
- Oregon pension and retirement distribution withholding: Oregon DOR 2026 Form OR-W-4 instructions, covers pension and annuity withholding by payers, opt-out tied to federal election, 8% default — <https://www.oregon.gov/dor/forms/FormsPubs/form-or-w-4-instr_101-402-1_2026.pdf>
  - HTTP headers and redirects · [before](changes/67d3d5b46c0561a16c455e54/wire.before.json) · [after](changes/67d3d5b46c0561a16c455e54/wire.after.json) · [diff](changes/67d3d5b46c0561a16c455e54/wire.diff)
- Pennsylvania pension and retirement distribution withholding: PA Personal Income Tax Guide Gross Compensation - eligible retirement plan distributions after retirement are not taxable PA compensation — <https://www.pa.gov/agencies/revenue/forms-and-publications/pa-personal-income-tax-guide/gross-compensation>
  - rendered HTML · [before](changes/f4789cd44e9c8a9b034c2a20/dom.before.html) · [after](changes/f4789cd44e9c8a9b034c2a20/dom.after.html) · [diff](changes/f4789cd44e9c8a9b034c2a20/dom.diff)
  - computed styles and layout · [before](changes/f4789cd44e9c8a9b034c2a20/styles.before.json) · [after](changes/f4789cd44e9c8a9b034c2a20/styles.after.json)
  - loaded resources · [before](changes/f4789cd44e9c8a9b034c2a20/assets.before.json) · [after](changes/f4789cd44e9c8a9b034c2a20/assets.after.json) · [diff](changes/f4789cd44e9c8a9b034c2a20/assets.diff)
  - HTTP headers and redirects · [before](changes/f4789cd44e9c8a9b034c2a20/wire.before.json) · [after](changes/f4789cd44e9c8a9b034c2a20/wire.after.json) · [diff](changes/f4789cd44e9c8a9b034c2a20/wire.diff)
- Pennsylvania pension and retirement distribution withholding: PA Dept of Revenue Employer Withholding page; 1099-R retirement income/withholding is filed under a separate Retirement Withholding account — <https://www.pa.gov/agencies/revenue/resources/tax-types-and-information/employer-withholding>
  - raw response · [before](changes/33640c03038249660dc6841f/body.before.bin) · [after](changes/33640c03038249660dc6841f/body.after.bin) · [diff](changes/33640c03038249660dc6841f/body.diff)
  - rendered HTML · [before](changes/33640c03038249660dc6841f/dom.before.html) · [after](changes/33640c03038249660dc6841f/dom.after.html) · [diff](changes/33640c03038249660dc6841f/dom.diff)
  - computed styles and layout · [before](changes/33640c03038249660dc6841f/styles.before.json) · [after](changes/33640c03038249660dc6841f/styles.after.json) · [diff](changes/33640c03038249660dc6841f/styles.diff)
  - loaded resources · [before](changes/33640c03038249660dc6841f/assets.before.json) · [after](changes/33640c03038249660dc6841f/assets.after.json) · [diff](changes/33640c03038249660dc6841f/assets.diff)
  - HTTP headers and redirects · [before](changes/33640c03038249660dc6841f/wire.before.json) · [after](changes/33640c03038249660dc6841f/wire.after.json) · [diff](changes/33640c03038249660dc6841f/wire.diff)
- https://www.pa.gov/content/dam/copapwp-pagov/en/revenue/documents/contactus/documents/address\_directory.pdf — <https://www.pa.gov/content/dam/copapwp-pagov/en/revenue/documents/contactus/documents/address_directory.pdf>
  - HTTP headers and redirects · [before](changes/33af4d11686cf26199a475e5/wire.before.json) · [after](changes/33af4d11686cf26199a475e5/wire.after.json) · [diff](changes/33af4d11686cf26199a475e5/wire.diff)
- https://www.pa.gov/content/dam/copapwp-pagov/en/revenue/documents/formsandpublications/formsforbusinesses/employerwithholding/documents/rev-415.pdf — <https://www.pa.gov/content/dam/copapwp-pagov/en/revenue/documents/formsandpublications/formsforbusinesses/employerwithholding/documents/rev-415.pdf>
  - HTTP headers and redirects · [before](changes/db9567046ac2989071f31dfe/wire.before.json) · [after](changes/db9567046ac2989071f31dfe/wire.after.json) · [diff](changes/db9567046ac2989071f31dfe/wire.diff)
- https://www.pa.gov/content/dam/copapwp-pagov/en/revenue/documents/formsandpublications/formsforindividuals/pit/documents/rev-1896.pdf — <https://www.pa.gov/content/dam/copapwp-pagov/en/revenue/documents/formsandpublications/formsforindividuals/pit/documents/rev-1896.pdf>
  - HTTP headers and redirects · [before](changes/e24a3ce548fe126a0358d523/wire.before.json) · [after](changes/e24a3ce548fe126a0358d523/wire.after.json) · [diff](changes/e24a3ce548fe126a0358d523/wire.diff)
- https://www.pa.gov/content/dam/copapwp-pagov/en/revenue/documents/formsandpublications/papersonalincometaxguide/documents/pitguide\_grosscompensation.pdf — <https://www.pa.gov/content/dam/copapwp-pagov/en/revenue/documents/formsandpublications/papersonalincometaxguide/documents/pitguide_grosscompensation.pdf>
  - HTTP headers and redirects · [before](changes/ad9058b79f7f817e4d6ffd6c/wire.before.json) · [after](changes/ad9058b79f7f817e4d6ffd6c/wire.after.json) · [diff](changes/ad9058b79f7f817e4d6ffd6c/wire.diff)
- https://www.pa.gov/content/dam/copapwp-pagov/en/revenue/documents/taxlawpoliciesbulletinsnotices/taxbulletins/pit/documents/pit\_bulletin\_2005-03.pdf — <https://www.pa.gov/content/dam/copapwp-pagov/en/revenue/documents/taxlawpoliciesbulletinsnotices/taxbulletins/pit/documents/pit_bulletin_2005-03.pdf>
  - HTTP headers and redirects · [before](changes/05c19889e07a5dc4a1741d14/wire.before.json) · [after](changes/05c19889e07a5dc4a1741d14/wire.after.json) · [diff](changes/05c19889e07a5dc4a1741d14/wire.diff)
- https://www.pa.gov/content/dam/copapwp-pagov/en/revenue/documents/taxlawpoliciesbulletinsnotices/taxbulletins/pit/documents/pit\_bulletin\_2005-05.pdf — <https://www.pa.gov/content/dam/copapwp-pagov/en/revenue/documents/taxlawpoliciesbulletinsnotices/taxbulletins/pit/documents/pit_bulletin_2005-05.pdf>
  - HTTP headers and redirects · [before](changes/b9a60e282dfb25b3580cc2cc/wire.before.json) · [after](changes/b9a60e282dfb25b3580cc2cc/wire.after.json) · [diff](changes/b9a60e282dfb25b3580cc2cc/wire.diff)
- https://www.pa.gov/content/dam/copapwp-pagov/en/revenue/documents/taxlawpoliciesbulletinsnotices/taxbulletins/pit/documents/pit\_bulletin\_2008-01.pdf — <https://www.pa.gov/content/dam/copapwp-pagov/en/revenue/documents/taxlawpoliciesbulletinsnotices/taxbulletins/pit/documents/pit_bulletin_2008-01.pdf>
  - HTTP headers and redirects · [before](changes/aece15b06cca0d56371faa1f/wire.before.json) · [after](changes/aece15b06cca0d56371faa1f/wire.after.json) · [diff](changes/aece15b06cca0d56371faa1f/wire.diff)
- Social Security contribution and benefit base — <https://www.ssa.gov/oact/cola/cbb.html>
  - raw response · [before](changes/2b5fd0690526aea4418b3a20/body.before.html) · [after](changes/2b5fd0690526aea4418b3a20/body.after.html) · [diff](changes/2b5fd0690526aea4418b3a20/body.diff)
  - rendered HTML · [before](changes/2b5fd0690526aea4418b3a20/dom.before.html) · [after](changes/2b5fd0690526aea4418b3a20/dom.after.html) · [diff](changes/2b5fd0690526aea4418b3a20/dom.diff)
  - computed styles and layout · [before](changes/2b5fd0690526aea4418b3a20/styles.before.json) · [after](changes/2b5fd0690526aea4418b3a20/styles.after.json) · [diff](changes/2b5fd0690526aea4418b3a20/styles.diff)
  - screenshot · [before](changes/2b5fd0690526aea4418b3a20/screenshot.before.png) · [after](changes/2b5fd0690526aea4418b3a20/screenshot.after.png)
  - loaded resources · [before](changes/2b5fd0690526aea4418b3a20/assets.before.json) · [after](changes/2b5fd0690526aea4418b3a20/assets.after.json) · [diff](changes/2b5fd0690526aea4418b3a20/assets.diff)
  - HTTP headers and redirects · [before](changes/2b5fd0690526aea4418b3a20/wire.before.json) · [after](changes/2b5fd0690526aea4418b3a20/wire.after.json) · [diff](changes/2b5fd0690526aea4418b3a20/wire.diff)

## Failed and incomplete checks

No failed or incomplete checks.

## Inventory changes


The JSON report lists every attempted URL, including unchanged sources and first captures.
