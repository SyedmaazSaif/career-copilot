#!/usr/bin/env node
// Pure filter tests for src/jobFilters.mjs — no browser, no test framework,
// just Node's built-in assert. Run: node scripts/test-job-filters.mjs
import assert from "node:assert/strict";
import { passesFilters, countMatches } from "../src/jobFilters.mjs";

let n = 0;
function check(name, fn) {
  fn();
  n += 1;
  console.log(`ok ${n} - ${name}`);
}

function job(over = {}) {
  return {
    title: "Senior Product Manager",
    company: "Acme",
    location: "Remote",
    tags: [],
    description: "AI product manager for a global SaaS",
    country: "Pakistan",
    salary_min: 90000,
    salary_max: 120000,
    employment_type: "full-time",
    eligibility: "Pakistan OK",
    red_flags: [],
    is_new: true,
    score: 80,
    ...over,
  };
}

check("no filters pass everything", () => {
  assert.equal(passesFilters(job(), {}), true);
});

check("every filter is strict AND (one miss hides the job)", () => {
  assert.equal(passesFilters(job({ score: 50 }), { topOnly: true }), false);
  assert.equal(passesFilters(job({ source: "remoteok" }), { source: "muse" }), false);
  assert.equal(passesFilters(job({ eligibility: "Restricted" }), { eligibility: "Pakistan OK" }), false);
  assert.equal(passesFilters(job({ employment_type: "contract" }), { empType: "full-time" }), false);
});

check("matching all active filters passes", () => {
  assert.equal(passesFilters(job({ source: "muse" }), { topOnly: true, source: "muse" }), true);
});

check("search needs every token", () => {
  assert.equal(passesFilters(job({ title: "Engineer", description: "something else" }), { search: "product manager" }), false);
});

check("country filter hides mismatch", () => {
  assert.equal(passesFilters(job(), { country: "Pakistan" }), true);
  assert.equal(passesFilters(job(), { country: "United States" }), false);
});

check("min salary keeps jobs without pay", () => {
  assert.equal(passesFilters(job({ salary_min: null, salary_max: null }), { minSalary: 80 }), true);
});

check("min salary hides below-min jobs", () => {
  assert.equal(passesFilters(job({ salary_min: 50000, salary_max: 50000 }), { minSalary: 80 }), false);
});

check("hideNoPay hides jobs without pay", () => {
  assert.equal(passesFilters(job({ salary_min: null, salary_max: null }), { hideNoPay: true }), false);
  assert.equal(passesFilters(job(), { hideNoPay: true }), true);
});

check("countMatches counts the AND result", () => {
  const jobs = [job(), job({ score: 50 }), job({ source: "remoteok" })];
  assert.equal(countMatches(jobs, { topOnly: true }), 2);
});

console.log(`\n${n} filter checks passed`);
