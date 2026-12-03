# Present the synthetic pricing review

Use a fresh local workspace. The SDK quickstart and exported worker always run locally. For a Windows presentation use a Linux environment such as WSL2 for the local Python runtime, which uses POSIX file locks. The VM handoff describes the separate Azure stage.

## Start Studio

On the VM use the verified Linux checkout. Select approved installations of Python 3.12, uv 0.11.16, Node 22/npm and a browser. For a fresh checkout, prepare the repository environment and both SDK wheels once. These commands use an ephemeral key in a shell variable. Disable shell tracing. Keep this terminal open for the foreground presentation. If using an existing local key file instead, set only `EVA_STORE_MAC_KEY_FILE` to its absolute path.

```sh
set +x
export LANGSMITH_TRACING=false LANGCHAIN_TRACING_V2=false
mkdir -p .demo-tmp/tmp
export TMPDIR="$PWD/.demo-tmp/tmp" UV_CACHE_DIR="$PWD/.demo-tmp/cache/uv" npm_config_cache="$PWD/.demo-tmp/cache/npm"
uv sync --frozen --extra trusted --extra hosted --group dev
export EVA_STORE_MAC_KEY="$(.venv/bin/python -c 'import secrets; print(secrets.token_hex(32))')"
(cd studio-ui && npm ci --no-audit --no-fund && npm run build)
.venv/bin/python scripts/build_api_docs.py --output studio-ui/dist/api-docs
.venv/bin/python scripts/build_sdk.py --ui-directory studio-ui/dist --output .demo-tmp/sdk
.venv/bin/python -m studio_lab.server --demo --port 8787
```

Read each of the five process-local codes from the terminal and enter it in a separate private browser context. Keep codes out of recordings. Open `http://127.0.0.1:8787`. Select **Switch fixture identity**, enter the code for the named role and select **Use fixture identity**. In a sandbox presentation steps 2–6 use real platform sign-in and the assigned app roles.

## 1. Run the SDK starter as developer

In a second local terminal follow **Prepare the local wheels** in the [pricing quickstart](quickstart-pricing-review.md), then run its install and test commands in an empty directory containing only those vendor wheels. Read the three independent reviewer outcomes aloud. The first request is approved and the other two are returned. Point out that the reviewer in this exercise is a fixture.

## 2. Build the review as analyst

Open **Builder → New workflow → Pricing change review → Open pricing canvas**. Place the Condition, In-flight check, Finance rules, AI summary (draft), Review and Save result blocks. In **Block settings**, select each source block and use **From**, **To** and **Connect** to make these connections.

| From | Exit | To |
| --- | --- | --- |
| Is an OPA in flight? | Yes | Check in-flight OPA |
| Is an OPA in flight? | No | Evaluate cited changes |
| Check in-flight OPA | Next | Evaluate cited changes |
| Evaluate cited changes | Next | Draft a request summary |
| Draft a request summary | Next | Review the exact proposal |
| Review the exact proposal | Approved | Publish the approved proposal |

Select **Check with server**. Also connect the AI summary to Save result and check again. Read the refusal on the AI block. Remove the connection to Save result, check again and select **Save draft**.

## 3. Test and confirm the cases as analyst

Under **Example cases** enter these fictional values. Use **Run cases** and read the observed rule route and actual decision for each row.

| Case name | Requested price | OPA in flight | Reviewer's action | Expected route | Expected outcome |
| --- | --- | --- | --- | --- | --- |
| above-reference | 120.00 | No | Approve | Send to review | Approved |
| below-reference | 105.00 | No | Return | Return | Returned |
| in-flight-opa | 120.00 | Yes | Return | Return | Returned |

Change the first expected outcome to Returned and run the cases. Read its failure and show that submission is disabled. Restore Approved and run them again. Read **Plain-language summary**, expand the block settings, then select **I have read the summary and it does what I meant**.

## 4. Submit as analyst and activate as release owner

Select **Submit for activation**. Show the submitted version and the analyst's identity. In the release owner's browser, open the pricing workflow. Review its frozen summary, access and case results. Select **Activate** and show the activation time and actor.

## 5. Submit and decide two requests

As **requester**, open the pricing workflow, enter 120.00 with no OPA in flight and select **Submit pricing request**. Record the displayed synthetic case and run identifiers. In the **reviewer** browser, refresh **Review inbox** and open the pending packet for this run. Read the labelled AI draft next to the rule finding, enter a decision reason and select **Approve packet**. As requester, select **Refresh status** to see Approved.

Select **Start a new request**. Use 105.00 with an OPA in flight, then submit. As reviewer, open the new pending packet, enter a fictional return reason and select **Return**. Refresh requester status and show the recorded reason.

## 6. Inspect both runs as analyst

Open **Run history** and select each run by its identifier. In **Pricing step history**, show the condition branch, source revision and generation, rule route, scripted model name, labelled AI draft, reviewer and timestamp. Compare the completed save in the approved run with the unreached save and return reason in the returned run.

## 7. Consume the activated result as developer

In the local Studio choose **API & SDK → Integrate this workflow**, select the activated version and **Python**, then **Download project**. Unpack the ZIP into an empty directory. Copy the platform-specific dependency wheels and the matching SDK wheel from step 1 into a `vendor/` directory there. From the extracted project, run these commands, entering the developer’s process-local fixture code on standard input when the worker requests it.

```sh
uv venv --offline --python 3.12 .venv
uv pip install --offline --no-index --python .venv/bin/python -r requirements.txt
.venv/bin/python -m unittest test_worker
.venv/bin/python pricing_request.py --origin http://127.0.0.1:8787 --database worker.sqlite --key quote-001
```

The pricing command generates and registers a fresh cited case, then submits it. In the separate **reviewer** browser, open the packet for its displayed run ID, read the findings, enter a reason and select **Approve packet**. Complete the review within the 30-minute evidence window. Return to the developer’s terminal and run both commands, using the same key and database.

```sh
.venv/bin/python worker.py --origin http://127.0.0.1:8787 --database worker.sqlite consume --key quote-001
.venv/bin/python worker.py --origin http://127.0.0.1:8787 --database worker.sqlite consume --key quote-001
```

Show the same run ID on both reads. The first completed consume records one effect and the second reports `effect_recorded: false`. If the first submission reports `unknown`, use `worker.py --origin http://127.0.0.1:8787 --database worker.sqlite replay --key quote-001` with the same developer code.

## Close the presentation

Read [what is simulated](demo-simulated.md) aloud. Stop the foreground Studio with Ctrl-C and verify port 8787 is closed. Unset the shell key with `unset EVA_STORE_MAC_KEY`.

## Repeat the local rehearsal

With the UI built, matching wheels prepared, and `STUDIO_BROWSER_EXECUTABLE` pointing to an installed Chromium browser, run the following from the repository root. Use a fresh evidence directory each time. On the managed Mac, run the command through the foreground resource guard specified in the workstation instructions.

```sh
.venv/bin/python scripts/pricing_demo_rehearsal.py --port 8787 --evidence .demo-tmp/presentation-1 --artifacts .demo-tmp/sdk --wheelhouse .demo-tmp/wheelhouse
```

The driver signs each role into a separate headless browser context and retains the actual Python download. It installs the worker from that ZIP against the same Studio, verifies replay and closes the server.
