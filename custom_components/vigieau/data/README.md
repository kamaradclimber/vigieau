# Curated municipal decrees

`municipal_decrees.json` maps the SHA-256 of a municipal-decree PDF to manually
reviewed restriction rules. The PDF itself is not shipped. At runtime, the
integration downloads a municipal-only PDF using an identifiable User-Agent,
hashes the bytes, and applies rules only when the checksum, INSEE code, and zone
type all match. Unmatched or inaccessible PDFs remain unknown.

To add a decree:

1. Download the URL from the API using the integration User-Agent
   (`HomeAssistant-Vigieau (+https://github.com/kamaradclimber/vigieau)`) and
   compute the SHA-256 of the exact PDF bytes. For example:

   ```sh
   curl -L -A 'HomeAssistant-Vigieau (+https://github.com/kamaradclimber/vigieau)' "$PDF_URL" -o municipal-order.pdf
   sha256sum municipal-order.pdf
   ```
2. Read the decree and add its checksum under `decrees`.
3. Restrict the entry to the relevant `commune_codes` and `zone_types`.
4. Set the zone type's `default` to `allowed` or `prohibited`, and add
   per-sensor `exceptions` where the decree explicitly differs from that
   default. Sensor keys are defined in `const.py`.
5. Keep `AEP`, `SOU`, and `SUP` separate. Do not infer an alert level unless the
   decree explicitly provides one; municipal rules can determine usage sensors
   while the alert-level sensors remain unknown.

For the Mizérieux order, the default is prohibited for AEP; animal watering and
maraîchage/cultures are allowed. Household vegetable gardens are not included
in that exception.
