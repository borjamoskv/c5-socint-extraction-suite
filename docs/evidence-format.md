# Evidence format: sha256-json-v2

This version intentionally changes roots from the unversioned v1 algorithm.

## Canonical encoding

Encode JSON as UTF-8 using Python `json.dumps` with `sort_keys=True`,
`ensure_ascii=False`, `separators=(",", ":")`, and `allow_nan=False`. Every
object key must be a string, including nested objects. Non-finite numbers are
rejected. Python tuples serialize as JSON arrays. This is a project-specific
encoding, not RFC 8785. Other implementations must reproduce Python's number
serialization; keep integer and floating-point representations intact.

## Tree construction

1. Sort top-level field names lexicographically.
2. For each field, encode `[field_name, value]` with the canonical encoding.
3. Hash each leaf as `SHA256(0x00 || encoded_pair)`.
4. Pair neighboring **binary** hashes in that order. Duplicate the last hash
   at each odd-length level.
5. Hash parents as `SHA256(0x01 || left_hash || right_hash)` until one remains.
6. Encode the final digest as lowercase hexadecimal. For an empty object, use
   `SHA256(0x02)`.

The tree is sensitive to field names, values, JSON types, and array order.

## Seal envelope

`seal_evidence(data)` returns a new top-level dictionary with `merkle_seal`:

```json
{
  "algorithm": "sha256-json-v2",
  "leaf_count": 4,
  "sealed_at": "2026-12-04T12:00:00+00:00",
  "merkle_root": "<64 lowercase hexadecimal characters>"
}
```

`leaf_count` counts the evidence fields excluding `merkle_seal`. The tree also
has one additional leaf binding the seal metadata object. To compute the root,
include the entire document but remove only `merkle_seal.merkle_root`. Thus the
algorithm identifier, field count, and recorded timestamp are also bound.
The example above is a schema illustration, not a valid test vector.

`verify_merkle_seal(document)` checks the exact seal fields, algorithm, field
count, root representation, and recomputed digest. It rejects legacy formats.
`--verify` rejects duplicate JSON keys at any depth and empty batches; every
document in a batch must verify.

The timestamp is a local clock reading. A valid hash proves internal integrity
relative to the supplied root, not who produced the evidence, whether the
source was truthful, or whether the local clock was correct. JSON whitespace
and object-key ordering are deliberately not authenticated.
