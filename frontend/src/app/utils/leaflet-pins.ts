import * as L from 'leaflet';

export type PinColor = 'red' | 'amber' | 'green' | 'blue';

const PIN_COLORS: Record<PinColor, { fill: string; stroke: string }> = {
  red: { fill: '#DC2626', stroke: '#991B1B' },
  amber: { fill: '#D97706', stroke: '#92400E' },
  green: { fill: '#16A34A', stroke: '#166534' },
  blue: { fill: '#0056D2', stroke: '#003B94' },
};

export function createPinIcon(color: PinColor): L.DivIcon {
  const palette = PIN_COLORS[color];
  const svg = `
    <svg xmlns="http://www.w3.org/2000/svg" width="30" height="40" viewBox="0 0 30 40">
      <path d="M15 1C7.82 1 2 6.82 2 14c0 9.64 13 24.5 13 24.5S28 23.64 28 14C28 6.82 22.18 1 15 1z"
            fill="${palette.fill}" stroke="#FFFFFF" stroke-width="2.5"/>
      <circle cx="15" cy="14" r="5" fill="#FFFFFF"/>
    </svg>
  `.trim();

  return L.divIcon({
    className: 'custom-pin-icon',
    html: svg,
    iconSize: [30, 40],
    iconAnchor: [15, 39],
    popupAnchor: [0, -36],
  });
}
