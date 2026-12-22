/** Accepted identity documents. Aadhaar is not asked for. */
export type DocumentType =
  | 'passport'
  | 'driving_licence'
  | 'voter_id'
  | 'pan_card'
  | 'other_government_id';

export type VerificationStatus = 'pending' | 'approved' | 'rejected';

export interface IdVerification {
  id: string;
  document_type: DocumentType;
  status: VerificationStatus;
  /** Shown when staff rejected the document; the member may submit again. */
  rejection_reason: string | null;
  submitted_at: string;
  reviewed_at: string | null;
}

export interface VerificationOverview {
  phone_verified: boolean;
  email_verified: boolean;
  id_verified: boolean;
  id_verification: IdVerification | null;
  can_submit: boolean;
  document_types: DocumentType[];
}

/** A picked file, sent by React Native's FormData from its uri. */
export interface PickedDocument {
  uri: string;
  type: string;
  name: string;
}
