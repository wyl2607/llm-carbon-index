export interface EnergySourceLabelStrings {
  energySourceModelEstimate: string;
  energySourceEcoLogits: string;
  energySourceParameterClass: string;
}

export function energySourceLabel(source: string, labels: EnergySourceLabelStrings): string {
  switch (source) {
    case 'ai_energy_score':
      return labels.energySourceModelEstimate;
    case 'ecologits':
      return labels.energySourceEcoLogits;
    case 'parameter_class_fallback':
      return labels.energySourceParameterClass;
    default:
      return source;
  }
}
