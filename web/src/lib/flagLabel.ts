/**
 * Human-readable flag label shared by the model table and detail modal.
 * Only flags with an explicit localized label are translated; any other flag
 * falls back to its raw identifier with underscores replaced by spaces.
 */
export function flagLabel(flag: string, labels: { flagUnknownSizeAssumedLarge: string }): string {
  if (flag === 'UNKNOWN_SIZE_ASSUMED_LARGE') return labels.flagUnknownSizeAssumedLarge;
  return flag.replace(/_/g, ' ');
}
