export type HealthLevel = 'normal' | 'watch' | 'at_risk' | 'critical' | 'unknown';
export interface ConnectionRequest { host: string; port: number; username: string; password: string; remember: boolean; config_name?: string | null; }
export interface SavedConnection { config_name: string; host: string; port: number; username: string; has_saved_password: boolean; }
export interface DiskSummary { device: string; model: string | null; serial: string | null; capacity: string | null; smart_supported: boolean; display_name: string; }
export interface SmartAttribute { id: number; name_en: string; name_cn: string; flag?: string | null; value?: number | null; worst?: number | null; thresh?: number | null; attr_type: string; updated?: string | null; when_failed?: string | null; raw_value: string; }
export interface HealthFinding { level: HealthLevel; message: string; related_attr_id?: number | null; }
export interface HealthReport { overall_level: HealthLevel; overall_passed?: boolean | null; findings: HealthFinding[]; summary_text: string; }
export interface DiskSmartReport { device: string; disk_info: DiskSummary; smart_supported: boolean; attributes: SmartAttribute[]; health: HealthReport; error?: string | null; }
export interface ProgressEvent { type: string; message: string; device?: string | null; }
