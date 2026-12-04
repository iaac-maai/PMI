// Generates the entire byte sequence from one safe fixture token.
export function syntheticIfc(token) {
  if (typeof token !== "string" || !/^[A-Z0-9_-]{1,32}$/.test(token)) return null;
  const lines = [
    "ISO-10303-21;", "HEADER;",
    "FILE_DESCRIPTION(('PMI_SYNTHETIC_OFFLINE_FIXTURE'),'2;1');",
    "FILE_NAME('synthetic.ifc','2026-01-01T00:00:00',('PMI'),('PMI'),'offline','offline','');",
    "FILE_SCHEMA(('IFC4'));", "ENDSEC;", "DATA;",
    "#1=IFCPROJECT('0000000000000000000000',$,'" + token + "',$,$,$,$,$,$);",
    "ENDSEC;", "END-ISO-10303-21;", ""
  ];
  return new TextEncoder().encode(lines.join("\n"));
}
