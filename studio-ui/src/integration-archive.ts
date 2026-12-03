const maxArchiveBytes = 32 * 1024 * 1024;
const maxEntries = 100;
const safeSegment = /^(?!\.{1,2}$)(?!.*\.$)[a-zA-Z0-9._-]+$/;
const reservedSegment = /^(?:con|prn|aux|nul|com[1-9]|lpt[1-9])(?:\.|$)/i;

function checksum(bytes: Uint8Array): number {
  let crc = 0xffffffff;
  for (const byte of bytes) {
    crc ^= byte;
    for (let bit = 0; bit < 8; bit++) {
      crc = (crc >>> 1) ^ (0xedb88320 & -(crc & 1));
    }
  }
  return (crc ^ 0xffffffff) >>> 0;
}

/** Package the server's project files as a deterministic, uncompressed ZIP. */
export function integrationArchive(
  files: Record<string, string>,
): Uint8Array<ArrayBuffer> {
  const entries = Object.entries(files);
  if (!entries.length || entries.length > maxEntries) {
    throw new Error("The project has an invalid number of files.");
  }
  const encoder = new TextEncoder();
  const names = new Set<string>();
  let localLength = 0;
  let centralLength = 0;
  const records = entries.map(([path, text]) => {
    if (
      path.length > 200 ||
      path
        .split("/")
        .some(
          (part) => !safeSegment.test(part) || reservedSegment.test(part),
        ) ||
      names.has(path.toLowerCase()) ||
      typeof text !== "string"
    ) {
      throw new Error("The project contains an invalid file entry.");
    }
    names.add(path.toLowerCase());
    const name = encoder.encode(path);
    const data = encoder.encode(text);
    const offset = localLength;
    localLength += 30 + name.length + data.length;
    centralLength += 46 + name.length;
    if (localLength + centralLength + 22 > maxArchiveBytes) {
      throw new Error("The project is too large to download.");
    }
    return { name, data, offset, crc: checksum(data) };
  });
  for (const name of names) {
    let separator = name.lastIndexOf("/");
    while (separator !== -1) {
      if (names.has(name.slice(0, separator))) {
        throw new Error("The project contains an invalid file entry.");
      }
      separator = name.slice(0, separator).lastIndexOf("/");
    }
  }
  const bytes = new Uint8Array(localLength + centralLength + 22);
  const view = new DataView(bytes.buffer);
  const word = (offset: number, value: number) =>
    view.setUint16(offset, value, true);
  const dword = (offset: number, value: number) =>
    view.setUint32(offset, value, true);
  let directory = localLength;
  for (const { name, data, offset, crc } of records) {
    // Stored files have equal compressed and uncompressed sizes. Use 1980-01-01.
    dword(offset, 0x04034b50);
    word(offset + 4, 20);
    word(offset + 12, 0x21);
    dword(offset + 14, crc);
    dword(offset + 18, data.length);
    dword(offset + 22, data.length);
    word(offset + 26, name.length);
    bytes.set(name, offset + 30);
    bytes.set(data, offset + 30 + name.length);

    dword(directory, 0x02014b50);
    word(directory + 4, 20);
    word(directory + 6, 20);
    word(directory + 14, 0x21);
    dword(directory + 16, crc);
    dword(directory + 20, data.length);
    dword(directory + 24, data.length);
    word(directory + 28, name.length);
    dword(directory + 42, offset);
    bytes.set(name, directory + 46);
    directory += 46 + name.length;
  }
  dword(directory, 0x06054b50);
  word(directory + 8, records.length);
  word(directory + 10, records.length);
  dword(directory + 12, centralLength);
  dword(directory + 16, localLength);
  return bytes;
}
