# Spec Tracer report: itsdangerous.mmd

**Verdict:** the diagram **conforms** to the code (decided by the Lean checker).

**Label: statically checked.** Each drawn element was compared with facts read from the code by a deterministic extractor. Nothing here is proved about how the code runs. Arrow labels are not checked.

## Diagram

~~~mermaid
%% itsdangerous 2.2.0 (BSD-3-Clause). Drawn by Claude, then corrected after the first check:
%% the ten "uses" links at the end were missing from the first draft and were reported as omissions.
classDiagram
    BadData <|-- BadSignature
    BadSignature <|-- BadTimeSignature
    BadTimeSignature <|-- SignatureExpired
    BadSignature <|-- BadHeader
    BadData <|-- BadPayload
    SigningAlgorithm <|-- NoneAlgorithm
    SigningAlgorithm <|-- HMACAlgorithm
    Signer <|-- TimestampSigner
    Serializer <|-- TimedSerializer
    Serializer <|-- URLSafeSerializerMixin
    URLSafeSerializerMixin <|-- URLSafeSerializer
    Serializer <|-- URLSafeSerializer
    URLSafeSerializerMixin <|-- URLSafeTimedSerializer
    TimedSerializer <|-- URLSafeTimedSerializer
    Signer ..> SigningAlgorithm : signs with
    Serializer ..> Signer : makes
    Serializer ..> _PDataSerializer : delegates to
    TimedSerializer ..> TimestampSigner
    URLSafeSerializerMixin ..> _PDataSerializer
    URLSafeSerializerMixin ..> _CompactJSON : default serializer
    Serializer ..> BadPayload : raises
    Serializer ..> BadSignature : raises
    Signer ..> BadSignature : raises
    Signer ..> HMACAlgorithm : default algorithm
    TimedSerializer ..> BadSignature : raises
    TimedSerializer ..> SignatureExpired : catches
    TimestampSigner ..> BadSignature : catches
    TimestampSigner ..> BadTimeSignature : raises
    TimestampSigner ..> SignatureExpired : raises
    URLSafeSerializerMixin ..> BadPayload : raises
~~~

## Coverage

18 of 18 classes drawn.

## In the diagram, not in the code

None.

## In the code, not in the diagram

Only links between drawn elements are listed.

None.

## Unknown

Names on drawn elements that the extractor could not resolve. A link may be hiding here.

None.

## Unchecked labels

- Signer to SigningAlgorithm: "signs with" (diagram line 18) — unverified
- Serializer to Signer: "makes" (diagram line 19) — unverified
- Serializer to _PDataSerializer: "delegates to" (diagram line 20) — unverified
- URLSafeSerializerMixin to _CompactJSON: "default serializer" (diagram line 23) — unverified
- Serializer to BadPayload: "raises" (diagram line 24) — unverified
- Serializer to BadSignature: "raises" (diagram line 25) — unverified
- Signer to BadSignature: "raises" (diagram line 26) — unverified
- Signer to HMACAlgorithm: "default algorithm" (diagram line 27) — unverified
- TimedSerializer to BadSignature: "raises" (diagram line 28) — unverified
- TimedSerializer to SignatureExpired: "catches" (diagram line 29) — unverified
- TimestampSigner to BadSignature: "catches" (diagram line 30) — unverified
- TimestampSigner to BadTimeSignature: "raises" (diagram line 31) — unverified
- TimestampSigner to SignatureExpired: "raises" (diagram line 32) — unverified
- URLSafeSerializerMixin to BadPayload: "raises" (diagram line 33) — unverified

## How much of this package is checkable

- 8 modules, 1199 lines, 18 classes, 55 functions
- 18 of 18 classes have at least one link to another class in the package
- 100% of parameters carry a type annotation (annotations are one of the two sources of "uses" links)
- 75% of call sites could be resolved to a target (33 could not)
- 0 names in annotations or base classes could not be resolved
- 0 state fields found

## Coupling

Values only; no thresholds are applied.

- Propagation cost: 0.281
- Dependency cycles: none

| Class | In | Out | Instability |
|---|---|---|---|
| itsdangerous._json._CompactJSON | 1 | 0 | 0.0 |
| itsdangerous.exc.BadData | 2 | 0 | 0.0 |
| itsdangerous.exc.BadHeader | 0 | 1 | 1.0 |
| itsdangerous.exc.BadPayload | 2 | 1 | 0.333 |
| itsdangerous.exc.BadSignature | 6 | 1 | 0.143 |
| itsdangerous.exc.BadTimeSignature | 2 | 1 | 0.333 |
| itsdangerous.exc.SignatureExpired | 2 | 1 | 0.333 |
| itsdangerous.serializer.Serializer | 3 | 4 | 0.571 |
| itsdangerous.serializer._PDataSerializer | 2 | 0 | 0.0 |
| itsdangerous.signer.HMACAlgorithm | 1 | 1 | 0.5 |
| itsdangerous.signer.NoneAlgorithm | 0 | 1 | 1.0 |
| itsdangerous.signer.Signer | 2 | 3 | 0.6 |
| itsdangerous.signer.SigningAlgorithm | 3 | 0 | 0.0 |
| itsdangerous.timed.TimedSerializer | 1 | 4 | 0.8 |
| itsdangerous.timed.TimestampSigner | 1 | 4 | 0.8 |
| itsdangerous.url_safe.URLSafeSerializer | 0 | 2 | 1.0 |
| itsdangerous.url_safe.URLSafeSerializerMixin | 2 | 4 | 0.667 |
| itsdangerous.url_safe.URLSafeTimedSerializer | 0 | 2 | 1.0 |
