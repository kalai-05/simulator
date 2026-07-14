export type StationType = 'macro' | 'micro' | 'pico' | 'femto';
export type StationTechnology = '4G' | '5G' | '6G';
export type StationStatus = 'active' | 'sleep' | 'off' | 'maintenance';

export interface BaseStation {
  id: string;
  name: string;
  station_type: StationType;
  technology: StationTechnology;
  latitude: number;
  longitude: number;
  max_tx_power_w: number;
  min_tx_power_w: number;
  coverage_radius_m: number;
  status: StationStatus;
  region: string | null;
  created_by: string | null;
  created_at: string;
  updated_at: string;
}

export interface BaseStationCreate {
  name: string;
  station_type: StationType;
  technology?: StationTechnology;
  latitude: number;
  longitude: number;
  max_tx_power_w: number;
  min_tx_power_w: number;
  coverage_radius_m?: number;
  region?: string | null;
}

export interface BaseStationUpdate {
  name?: string;
  station_type?: StationType;
  technology?: StationTechnology;
  latitude?: number;
  longitude?: number;
  max_tx_power_w?: number;
  min_tx_power_w?: number;
  coverage_radius_m?: number;
  status?: StationStatus;
  region?: string | null;
}
