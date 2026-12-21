"""Decode chosen columns of pinned nflverse play archives using base R."""

import subprocess
from pathlib import Path

import polars as pl

RDS_FIELDS = """
args <- commandArgs(trailingOnly=TRUE)
d <- readRDS(args[1])
stopifnot(!anyNA(d$season_type), all(args[-1] %in% names(d)))
write.csv(d[d$season_type == 'REG', args[-1]], row.names=FALSE)
"""


def read_regular_plays(path: Path, fields: list[str]) -> pl.DataFrame:
    command = ["Rscript", "--vanilla", "-e", RDS_FIELDS, str(path), *fields]
    return pl.read_csv(
        subprocess.check_output(command), null_values="NA", infer_schema_length=None
    )
