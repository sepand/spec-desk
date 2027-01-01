# Implementation Plan: Visitor parking passes

## Summary

A web page for residents and one lookup page for guards. Both use the same small server.

## Technical approach

Passes are kept in one table. A pass is open, expired or cancelled. This serves FR-001 and FR-006.

- The lookup page reads the table and shows one answer. It serves FR-005.
- A job looks every minute for passes that have ended. It serves FR-004.

## Left out

No payment and no camera reading in this version.
