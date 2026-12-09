// Losslessly recompress PNG image data in dist; supplied public/source artwork is untouched.
import { Buffer } from "node:buffer";
import { createHash } from "node:crypto";
import { readdir, readFile, writeFile } from "node:fs/promises";
import { URL } from "node:url";
import { crc32, deflateSync, inflateSync } from "node:zlib";

const directory = new URL("../dist/brand/", import.meta.url);
const files = [];
for (const name of (await readdir(directory))
  .filter((n) => n.endsWith(".png"))
  .sort()) {
  const path = new URL(name, directory);
  const source = await readFile(path);
  const chunks = [];
  for (let offset = 8; offset < source.length;) {
    const length = source.readUInt32BE(offset);
    const end = offset + length + 12;
    if (end > source.length) throw new Error(`Invalid PNG: ${name}`);
    chunks.push({
      type: source.toString("ascii", offset + 4, offset + 8),
      bytes: source.subarray(offset, end),
      data: source.subarray(offset + 8, end - 4),
    });
    offset = end;
  }
  const raw = inflateSync(
    Buffer.concat(chunks.filter((c) => c.type === "IDAT").map((c) => c.data)),
  );
  const compressed = deflateSync(raw, { level: 9 });
  const chunk = Buffer.alloc(compressed.length + 12);
  chunk.writeUInt32BE(compressed.length);
  chunk.write("IDAT", 4, "ascii");
  compressed.copy(chunk, 8);
  chunk.writeUInt32BE(crc32(chunk.subarray(4, -4)), chunk.length - 4);
  let inserted = false;
  const optimized = Buffer.concat([
    source.subarray(0, 8),
    ...chunks.flatMap((c) => {
      if (c.type !== "IDAT") return [c.bytes];
      if (inserted) return [];
      inserted = true;
      return [chunk];
    }),
  ]);
  const shipped = optimized.length < source.length ? optimized : source;
  await writeFile(path, shipped);
  files.push({
    path: `/brand/${name}`,
    suppliedBytes: source.length,
    shippedBytes: shipped.length,
    shippedSha256: createHash("sha256").update(shipped).digest("hex"),
  });
}
await writeFile(
  new URL("asset-sizes.json", directory),
  JSON.stringify(
    {
      command: "npm --prefix frontend run build",
      optimization:
        "Lossless PNG IDAT recompression; unchanged pixels and metadata",
      files,
    },
    null,
    2,
  ) + "\n",
);
