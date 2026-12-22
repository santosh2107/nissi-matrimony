import { apiClient } from './client';
import { ApiResponse } from './types';
import {
  DocumentType,
  IdVerification,
  PickedDocument,
  VerificationOverview,
} from './verificationTypes';

function unwrap<T>(response: { data: ApiResponse<T> }): T {
  return response.data.data as T;
}

export const verificationService = {
  mine: async () =>
    unwrap(
      await apiClient.get<ApiResponse<VerificationOverview>>(
        '/verification/me',
      ),
    ),

  /** Optional. Staff review the document, which is deleted after their decision. */
  submit: async (
    documentType: DocumentType,
    front: PickedDocument,
    back: PickedDocument | null,
  ) => {
    const form = new FormData();
    form.append('document_type', documentType);
    form.append('front', front as unknown as Blob);
    if (back) {
      form.append('back', back as unknown as Blob);
    }
    return unwrap(
      await apiClient.post<ApiResponse<IdVerification>>(
        '/verification/requests',
        form,
        {
          headers: { 'Content-Type': 'multipart/form-data' },
          timeout: 60000,
        },
      ),
    );
  },
};
