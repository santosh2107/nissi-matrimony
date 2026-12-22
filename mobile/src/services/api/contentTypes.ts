/** Mirrors backend/app/modules/content and platform schemas. */

export type BannerTone = 'info' | 'promo';

/** A text banner on Home. `link` is a path inside the app, such as "premium". */
export interface Banner {
  id: string;
  title: string;
  body: string;
  link: string | null;
  link_label: string | null;
  tone: BannerTone;
}

export type PageSlug = 'about' | 'faq' | 'terms' | 'privacy' | 'contact';

export interface InfoPage {
  slug: PageSlug;
  title: string;
  body: string;
  version: number;
  updated_at: string;
}

/** Switches and notices the app reads; nothing secret or member-specific. */
export interface AppConfig {
  banners_enabled: boolean;
  maintenance_message: string;
  support_email: string;
  support_phone: string;
  min_app_version: string;
}

export type MasterCategory =
  | 'education'
  | 'profession'
  | 'religion'
  | 'mother_tongue'
  | 'state'
  | 'city';

export interface MasterItem {
  id: string;
  category: MasterCategory;
  label: string;
  parent_id: string | null;
}
