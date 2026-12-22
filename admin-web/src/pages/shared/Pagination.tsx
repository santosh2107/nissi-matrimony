import '../profiles/Profiles.css';

export function Pagination(props: {
  page: number;
  pageSize: number;
  total: number;
  noun: string;
  onChange: (page: number) => void;
}) {
  const pages = Math.max(Math.ceil(props.total / props.pageSize), 1);
  return (
    <div className="profiles__pagination">
      <button
        className="profiles__button"
        disabled={props.page <= 1}
        onClick={() => props.onChange(props.page - 1)}>
        Previous
      </button>
      <span>
        Page {props.page} of {pages} ({props.total} {props.noun})
      </span>
      <button
        className="profiles__button"
        disabled={props.page >= pages}
        onClick={() => props.onChange(props.page + 1)}>
        Next
      </button>
    </div>
  );
}

export function LoadError({ message, onRetry }: { message: string; onRetry: () => void }) {
  return (
    <div className="profiles__notice profiles__notice--error" role="alert">
      <p>{message}</p>
      <button className="profiles__button" onClick={onRetry}>
        Try again
      </button>
    </div>
  );
}
