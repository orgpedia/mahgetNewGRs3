# mahgetNewGRs3

The Maharashtra GR crawler: the GRs listed on `gr.maharashtra.gov.in`, their PDFs, and their copies on
HuggingFace (`Orgpedia/mahGRs`), archive.org and the Wayback Machine. See `SPEC.md`.

## Running

```
make install     # uv sync
make test
make stage0      # the old records from mahgetNewGRs, mahgetGR and mah2024 into import/; a report in logs/
```

`make help` lists every command. The old repositories are expected beside this one (`../mahgetNewGRs`,
`../mahgetGR`, `../mah2024`); set `OLD_NEWGRS`, `MAHGETGR` or `MAH2024` otherwise.
