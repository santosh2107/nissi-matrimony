import { useCallback, useRef, useState } from 'react';
import { FormErrors, toFormErrors } from '../services/api';

const NO_ERRORS: FormErrors = { fields: {} };

/** Runs a form's request once at a time and exposes its progress and errors. */
export function useSubmit() {
  const [isSubmitting, setSubmitting] = useState(false);
  const [errors, setErrors] = useState<FormErrors>(NO_ERRORS);
  const inFlight = useRef(false);

  const submit = useCallback(async (request: () => Promise<void>) => {
    if (inFlight.current) {
      return;
    }
    inFlight.current = true;
    setSubmitting(true);
    setErrors(NO_ERRORS);
    try {
      await request();
    } catch (error) {
      setErrors(toFormErrors(error));
    } finally {
      inFlight.current = false;
      setSubmitting(false);
    }
  }, []);

  return { submit, isSubmitting, errors, setErrors };
}
