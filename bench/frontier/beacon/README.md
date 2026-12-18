# Independent drand verification

The original [GitHub activity archive](../activity.json) captured publication
times and compared two public responses. This subsequent check authenticates
the BLS signatures on rounds **6735523** and **6735536**. Both passed, including
the negative controls. The archive retains its original description.

Use a disposable Node environment outside the repository. The project and
the numerical validator do not need JavaScript packages. From the repo root
with Node.js 24 and npm available, run the following in PowerShell.

```powershell
$temp = Join-Path ([IO.Path]::GetTempPath()) ([guid]::NewGuid().ToString())
New-Item -ItemType Directory -Path $temp | Out-Null
npm.cmd install --prefix $temp --cache "$temp/.cache" --ignore-scripts --no-save --no-package-lock --no-audit --no-fund @noble/curves@1.9.7
node.exe bench/frontier/beacon/verify.cjs $temp
```

Only the npm installation needs network access. The verifier checks the
versions of both `@noble/curves` and its dependency `@noble/hashes` (1.8.0).
For a separate registration, supply its independently committed round and
a raw default-chain v1 JSON response. Use `-` for standard input.

```powershell
node.exe bench/frontier/beacon/verify.cjs $temp $registeredRound $responsePath
```

Require exit 0. The raw mode checks the expected round, signature and
randomness. Bind the identical verified bytes to the registration separately.
Never select the expected round from the response itself.

## Evidence

The [drand client](https://github.com/drand/drand-client#readme) publishes
the default-chain public key and hash. The script reconstructs the chain hash
using the period, genesis time, key and [group hash](https://api.drand.sh/8990e7a9aaed2ffed73dbd7092123d6f289930540d7651336225dc172e51b2ce/info).
The [proof inputs](proof.json) include only that group hash and the two
missing predecessor signatures. Each matched the preceding public round on
both `api.drand.sh` and `api2.drand.sh` during capture.

Following the [drand specification](https://docs.drand.love/docs/specification/),
verify the published signature against SHA-256 of the preceding signature
concatenated with the unsigned 64-bit big-endian round. Check that SHA-256
of the verified signature equals the recorded randomness. Repeating the
verification with a changed round and a changed predecessor must fail.

Historical mode checks the registration IDs and round numbers against the
archive and the scheduled time against its GitHub events. Keep the separate
study registration replay. The BLS proof authenticates the beacon only.
It cannot authenticate GitHub timestamps, prove preregistration or certify
the study outcome.
