# Scheduled-time status regression

Base: `583c251059b1c00b8136c5d6e176a876f4c712e3`.

Before production edits, the new test was copied unchanged into an untouched archive, using the existing dependency installation:

```sh
mkdir -p /tmp/j1208-base
git -c safe.directory=/work archive HEAD | tar -x -C /tmp/j1208-base
ln -s /work/web/node_modules /tmp/j1208-base/web/node_modules
cp web/test/scheduledTimeRegression.test.mjs /tmp/j1208-base/web/test/
cd /tmp/j1208-base/web && node --experimental-strip-types --test test/scheduledTimeRegression.test.mjs
```

Completed red output:

```text
✖ October fixture 777946 is not presented as live in December (575.970074ms)
ℹ tests 1
ℹ suites 0
ℹ pass 0
ℹ fail 1
ℹ cancelled 0
ℹ skipped 0
ℹ todo 0
ℹ duration_ms 825.631884

✖ failing tests:

test at test/scheduledTimeRegression.test.mjs:9:1
✖ October fixture 777946 is not presented as live in December (575.970074ms)
  AssertionError [ERR_ASSERTION]: The input did not match the regular expression /START TIME PASSED/. Input:

  '<span class="chip-arena slant chip-arena-market"><span><span class="live-dot" aria-hidden="true"></span>LIVE</span></span>'

      at TestContext.<anonymous> (file:///tmp/j1208-base/web/test/scheduledTimeRegression.test.mjs:22:14)
      at async Test.run (node:internal/test_runner/test:1409:7)
      at async startSubtestAfterBootstrap (node:internal/test_runner/harness:387:3) {
    generatedMessage: true,
    code: 'ERR_ASSERTION',
    actual: '<span class="chip-arena slant chip-arena-market"><span><span class="live-dot" aria-hidden="true"></span>LIVE</span></span>',
    expected: /START TIME PASSED/,
    operator: 'match',
    diff: 'simple'
  }
```

After implementation, with the identical test:

```sh
cd /work/web && node --experimental-strip-types --test test/scheduledTimeRegression.test.mjs
```

Completed green output:

```text
✔ October fixture 777946 is not presented as live in December (564.216467ms)
ℹ tests 1
ℹ suites 0
ℹ pass 1
ℹ fail 0
ℹ cancelled 0
ℹ skipped 0
ℹ todo 0
ℹ duration_ms 827.744748
```

This is diagnostic UI evidence using a fixed clock and fixture, not evidence of a successful scheduled update, grading recovery, real-time match status, independent QA, landing, or a post-merge rebuild. The read-only ops observation cited in the task concerned the earlier failed run; recovery requires evidence from an existing scheduled invocation.
