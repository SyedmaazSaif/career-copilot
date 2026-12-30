// Pure job-filter predicates. No React, no browser — data in, boolean out — so
// the AND-combination rule is testable with plain Node (scripts/test-job-filters.mjs).
//
// The rule: every active filter must HIDE a non-matching job (strict AND), never
// just sort or dim it. The Jobs page shows "Showing X of Y jobs" from the result.

// `countryOfJob` lets the caller keep its own location->country fallback; by
// default we read the backend-stored job.country.
export function passesFilters(job, f, countryOfJob) {
  // Search: every whitespace-separated token must appear somewhere in the text.
  const tokens = (f.search || "").toLowerCase().split(/\s+/).filter(Boolean);
  if (tokens.length) {
    const hay = [
      job.title,
      job.company,
      job.location,
      (job.tags || []).join(" "),
      job.description,
    ]
      .join(" ")
      .toLowerCase();
    if (!tokens.every((t) => hay.includes(t))) return false;
  }

  if (f.newOnly && !job.is_new) return false;
  if (f.hasSalary && !(job.salary_max || job.salary_min)) return false;
  if (f.topOnly && (job.score || 0) < 70) return false;

  if (f.country) {
    const c = countryOfJob ? countryOfJob(job) : job.country || "";
    if (c !== f.country) return false;
  }
  if (f.source && job.source !== f.source) return false;
  if (f.visaSponsorship && !job.visa_sponsorship) return false;
  if (f.relocation && !job.relocation) return false;
  if (f.empType && job.employment_type !== f.empType) return false;
  if (f.eligibility && job.eligibility !== f.eligibility) return false;
  if (f.flagsOnly && !(job.red_flags || []).length) return false;

  // Minimum pay in USD/year (f.minSalary is in thousands). Jobs with no pay
  // info are kept — a min-pay filter must not silently hide them — unless the
  // caller explicitly asked to hide jobs without pay (f.hideNoPay).
  const top = job.salary_max ?? job.salary_min ?? null;
  if (f.minSalary > 0) {
    if (top == null) {
      if (f.hideNoPay) return false;
    } else if (top < f.minSalary * 1000) {
      return false;
    }
  } else if (f.hideNoPay && top == null) {
    return false;
  }

  return true;
}

// Count of a tab's jobs that match every active filter. Mirrors the
// "Showing X of Y jobs" line the Jobs page renders.
export function countMatches(jobs, f, countryOfJob) {
  return (jobs || []).filter((j) => passesFilters(j, f, countryOfJob)).length;
}
