import assert from "node:assert/strict";
import { test } from "node:test";
import {
  approvalAction,
  approvalLabel,
  approvalRefusal,
} from "../src/rule-approval.ts";

const pending = {
  status: "unapproved",
  is_author: false,
  shared: true,
  approved_at: null,
};

test("only another person with approval rights can approve a shared version", () => {
  assert.equal(approvalAction(pending, true), "approve");
  assert.equal(approvalAction(pending, false), "status");
  assert.equal(approvalAction({ ...pending, is_author: true }, true), "author");
  assert.equal(
    approvalAction({ ...pending, shared: false, is_author: true }, false),
    "share",
  );
  assert.equal(
    approvalAction({ ...pending, status: "approved" }, true),
    "status",
  );
  assert.equal(approvalAction(undefined, true), "status");
});

test("approval status uses UTC and distinguishes an unread status", () => {
  assert.equal(approvalLabel(pending), "Waiting for approval");
  assert.equal(approvalLabel(undefined), "Approval status unavailable");
  assert.equal(
    approvalLabel({
      status: "approved",
      approved_at: "2026-11-01T10:12:13-05:00",
    }),
    "Approved by a second person · 2026-11-01 15:12:13 UTC",
  );
});

test("approval refusals have distinct instructions", () => {
  assert.match(
    approvalRefusal({ code: "rule_approval_mismatch" }),
    /Reload and read/,
  );
  assert.match(
    approvalRefusal({ code: "independent_approver_required" }),
    /different person/,
  );
  assert.match(approvalRefusal({ code: "unavailable" }), /no longer available/);
});
