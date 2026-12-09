export type MetadataKey = "asset" | "comment" | "version";

export function metadataEntries(
  patch: unknown,
): [MetadataKey, string | number][] {
  if (!patch || typeof patch !== "object" || Array.isArray(patch)) {
    throw new Error("Metadata patch must be an object");
  }
  return Object.entries(patch).map(([key, value]) => {
    if (key === "version") {
      if (
        typeof value !== "number" ||
        !Number.isInteger(value) ||
        value < 1 ||
        value > 9999
      ) {
        throw new Error("Version must be an integer from 1 to 9999");
      }
      return [key, value];
    }
    if (key !== "asset" && key !== "comment")
      throw new Error("Metadata field is not exposed");
    if (typeof value !== "string" || value.length > 500)
      throw new Error("Metadata text exceeds its limit");
    return [key, value];
  });
}
