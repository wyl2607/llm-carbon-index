export interface EnergySourceLabelStrings {
  energySourceBenchmarkMeasured: string;
  energySourceParameterClass: string;
}

export function energySourceLabel(source: string, labels: EnergySourceLabelStrings): string {
  switch (source) {
    case 'ml_energy':
      return labels.energySourceBenchmarkMeasured;
    case 'parameter_class_fallback':
      return labels.energySourceParameterClass;
    default:
      return source;
  }
}
