"""Standalone synthetic byte verifier invoked by the local emulator harness."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from native_contract import NativeJob

def main():
    job_data=json.loads(sys.stdin.readline())
    byte_hex=sys.stdin.readline().rstrip("\r\n")
    if len(byte_hex)>32768:
        raise ValueError("Synthetic input too large")
    data=bytes.fromhex(byte_hex)
    job=NativeJob(**job_data)
    if not data.startswith(b"ISO-10303-21;\nHEADER;\nFILE_DESCRIPTION(('PMI_SYNTHETIC_OFFLINE_FIXTURE')"):
        raise ValueError("Synthetic fixture marker required")
    if sha256(data).hexdigest()!=job.source_sha256 or sha256(Path(__file__).read_bytes()).hexdigest()!=job.engine_sha256:
        raise ValueError("Native fingerprint mismatch")
    artifact=json.dumps({"contract":"pmi-native-synthetic/1","project_id":job.project_id,
                         "revision_id":job.revision_id,"source_sha256":job.source_sha256,
                         "engine_sha256":job.engine_sha256,"scope":job.scope},sort_keys=True)
    print(json.dumps({"revision_id":job.revision_id,"source_sha256":job.source_sha256,
                      "engine_sha256":job.engine_sha256,"lease_id":job.lease_id,
                      "artifact_sha256":sha256(artifact.encode()).hexdigest(),"artifact":artifact}))

if __name__=="__main__":
    main()
