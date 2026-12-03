# The Azure target and the model seam

## Part 1. The model seam

**Where the model is called today:** `Studio.invoke(operation, values)` in `studio_lab/runtime.py:1451-1503`, called at `:1207` and `:1211`. The scripted reply for `model.summary.v1` is built from the inputs `customer_name` and `description` (`:1499-1502`), and the SDK's contract allows only that model operation (`packages/eva-workflow-sdk/src/eva_workflow_sdk/contracts.py:221-222`). After the security commits, `origins.classify_origin` labels anything from an unknown producer as an AI draft.

**Build one adapter interface, and route every model call through it:**

```python
class ModelAdapter(Protocol):
    def invoke(self, operation_id: str, inputs: Mapping[str, object]) -> Reply: ...

@dataclass(frozen=True)
class Reply:
    status: Literal["candidate", "refused", "unavailable"]
    output: Mapping[str, object] | None
    requested_model: str
    served_model: str
```

Keep it this small. A scripted adapter needs no more.

Rules for the seam:

- The adapter is chosen by deployment configuration, one setting (for example `STUDIO_MODEL_ADAPTER=scripted`). It is never chosen by anything inside a workflow.
- A workflow pins the operation, as it does today. The operation carries a connection label (`scripted-model`, `studio_lab/fixtures.py:46-58`) that is part of the release's digest; leave it as it is. A workflow never names a model or a provider. Add no fields to the `Workflow` format.
- Every reply is validated against the operation's output schema. A reply that fails is treated as `refused`; the run goes to the reviewer with no AI draft.
- Everything an adapter returns is classified as an AI draft, whatever adapter it is.
- A status other than `candidate` never fails the run silently and never switches to another model. The run records the status and continues to rules and review without the draft.
- Each run records `requested_model` and `served_model` so the run view can show them.
- Build only the `scripted` adapter, by moving today's scripted reply behind the interface.

**Later, not now:** an `azure` adapter that calls an Azure-hosted model with the container app's managed identity and no stored key. Leave a stub class that raises "not configured". Do not call any real endpoint. The route, the model and the identity are not agreed.

## Part 2. What stops the Studio being deployed today

| Problem | Where |
|---|---|
| Binds to `127.0.0.1` only | `studio_lab/server.py:208` |
| Rejects any Host header that is not local | `server.py:140` |
| Rebuilds the request URL as `http://`, so every POST behind TLS fails the origin check | `server.py:157`; `api.py:131-136` |
| Serves the API through a test client inside `http.server`; the worker is a thread | `server.py:156`, `:265-288` |
| Sessions held in memory | `api.py:82-110`, `:124` |
| Cookies set without `Secure` | `api.py:233`, `:258-260` |
| Temporary SQLite database unless `--database` is given; file locks | `server.py:224`; `runtime.py:72-80` |
| Access codes printed to the console | `server.py:293-295` |
| No health route | none exists |
| No ASGI server in the lock file | add `uvicorn` |
| No container file or infrastructure template | none exists |

## Part 3. The smallest deployable shape

One container, one replica.

- **Azure Container Apps**, one app, one replica, with its built-in sign-in turned on and set to require sign-in for every request.
- **Azure Container Registry** for the image.
- **Log Analytics** for container logs. Metadata only; no request content.
- **A user-assigned managed identity** on the app, unused for now, ready for the model later.
- **Storage:** SQLite on the container's local disk, reseeded with the synthetic data at start. A restart resets the demo; say so in `docs/demo-simulated.md`. Do not put SQLite on a file share.
- **The integrity key** (`EVA_STORE_MAC_KEY`): a Container Apps secret, generated at deployment, never in the image or the template's defaults.

## Part 4. What to build for deployment

1. **A production entry point.** Serve the FastAPI app with `uvicorn`, bound to `0.0.0.0` on one port, with the worker started in the same process. Keep `python -m studio_lab.server` unchanged for local use.
2. **Configuration by environment variable,** with safe defaults that match today's local behaviour: listen address, allowed hosts, public base URL (for the origin check), database path, model adapter, sign-in mode (`local` or `entra`).
3. **A health route,** `GET /healthz`, that returns no data and needs no sign-in. It is the only route that does not; in the platform's sign-in settings it is the one excluded path.
4. **Sign-in mode `entra`.** In this mode:
   - No access codes are generated, printed or accepted. The routes `/api/session/identity` and the fixture sign-in are disabled.
   - The signed-in person comes from the headers the platform adds after sign-in (`X-MS-CLIENT-PRINCIPAL` and its companions). Trust them only in this mode.
   - The Studio's subject for a person is their object ID from the token, never a display name or email, because the independence rules compare subjects.
   - The Studio's own session and its request-forgery check stay; the session is created from the principal on the first request.
   - The person's app roles map to the Studio's permissions. Five roles, matching the demo identities in `REPO-AND-ENV.md` section 6: `Developer`, `Analyst`, `ReleaseOwner`, `Requester`, `Reviewer`. A person with no role gets no permissions.
   - A request with no principal header is refused, as a second check behind the platform's.
   - The principal is checked on every request against the session's subject, and roles are read again each time.
   - The sign-in registration is set so that only people assigned a role can sign in.
   - The routes that grant rights from inside the Studio are disabled; rights come from roles.
   - The Finance checks use a second store of grants keyed by subject (`studio_lab/finance.py:64-89`). Create the grant a role implies when a person first signs in, keyed by their object ID.
   - Sessions expire when idle.
   - The server refuses to start in `local` mode on any address that is not the local machine, so a container can never print or accept access codes.
   - Cookies are `Secure`, and the origin check uses the public base URL.
5. **A container file.** A slim Python 3.12 base image, a non-root user, the built UI copied in, no development tools. Build the UI and the SDK in a build stage.
6. **An infrastructure template** (Bicep), with parameters for the resource group, region, image, tenant ID and the client ID of the sign-in registration. No secrets in defaults. It creates only what Part 3 lists, plus one role assignment that lets the app's identity pull images from the registry, scoped to that registry. The integrity key is generated by the deployment command at deploy time and passed as a secure parameter; it has no default.
7. **A tear-down note:** the commands that remove what the template created.

If Docker, the Azure command line or Bicep is not installed, you may not install it yourself. Write the container file and the template, check them by reading, and stop: the operator decides where they are built and validated. Do not deploy until the operator gives the go-ahead.

## Part 5. What the operator must supply before deployment

| Item | Who |
|---|---|
| Subscription and resource group for the sandbox | Operator |
| Region | Operator |
| A sign-in (app) registration in the tenant, with the five app roles and the container app's redirect address, and the people assigned to roles | Operator or a tenant administrator |
| Confirmation that the customer's security contact knows a synthetic-data demo is being deployed | Operator |

## Part 6. Never reachable without sign-in

Everything under `/api/` grants or assumes rights. In particular: session and identity routes, tool approval, submit, activate, reviews and decisions, the Finance routes, grants, logic and extension routes, the export route, run events and evidence. The local Finance desk app and `eva-workflow dev` are for local use only and are not part of the image.

## Part 7. Checks for the deployment

- **D1:** with sign-in mode `entra`, a request without the principal header gets 401 on every `/api/` route; `/healthz` gets 200.
- **D1 also covers:** the principal is checked on every request, so a session whose header changes or disappears is refused; the session cookie is marked secure and expires when idle.
- **D2:** a principal with the `Analyst` role can author and submit for activation and cannot activate; with `ReleaseOwner` it can activate. A principal with no role can do nothing. The subject stored is the object ID. The routes that grant rights return 404. These run locally as tests, with the headers set by the test.
- **D3:** in `entra` mode the server prints no access code and the fixture sign-in route returns 404.
- **D4, once a container tool is available:** the image runs as a non-root user and starts with only the documented environment variables.
- **D5, after deployment:** steps 2 to 6 of the demo script pass against the deployed address. Steps 1 and 7 are always shown against the local Studio in the demo.

## Part 8. Not agreed: the exported project calling the deployed Studio

The export's transport accepts only local addresses, and built-in sign-in expects a person in a browser. For the exported project to call the deployed Studio, two things are needed: a transport that is not local-only, and a way for a non-interactive caller to obtain a token carrying a role. Neither is decided. Do not build either until the operator says how callers should sign in. In the demo, step 7 is always shown against the local Studio and `docs/demo-simulated.md` says so. Part 8 is Release 1 work.
