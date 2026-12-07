---
title: P(sold) can condition on the shortlist when no floor list exists
date: 2026-12-07
category: logic-errors
module: market model
problem_type: scoping
component: p_sold
symptoms:
  - "P(sold) was not evaluable: 0 of 3 years had a floor list"
  - "M5 had no estimate of whether a target would sell at all"
root_cause: over_strict_requirement
resolution_type: code_fix
severity: medium
tags: [market, p_sold, shortlist]
---

# P(sold) can condition on the shortlist when no floor list exists

## Problem

M3 defined P(sold) as P(sold | brought to the floor) and refused to use the
feed's pool as a stand-in, because the unsold feed is "the whole registered
pool". No year has a floor list, so P(sold) was never estimated.

## What changed the picture

The feed's pool is not every registration. It matches the published auction
shortlist in size: 402 against 405 in 2023, 332 against 333 in 2024, 575 against
574 in 2025. The 2027 input will also be a shortlist. So P(sold | shortlisted)
can be estimated for every year, and it is the question a bidder planning for
the auction day actually needs answered. It includes players who are never
called in the accelerated round, and counts them as unsold.

## Solution

- Each year's `meta.json` carries `pool_is_shortlist: true`, written by the
  dataset builders.
- `MarketYear.p_sold_rows()` returns floor rows when a floor list exists, else
  the whole shortlisted pool. Floor and shortlist years are never mixed in one
  fit.
- The logistic model beats the band sale-rate baseline in both verdict folds
  (log loss 0.472 against 0.490, and 0.476 against 0.492). `predict()` serves
  it only because that verdict holds.

This reversed a decision the owner had approved in M3, and needed the owner's
approval again (remediation F5).

## How to apply

Pass `on_floor=True` for every shortlisted player when calling
`market.predict`. If a floor list is ever sourced, it takes precedence for its
year.
