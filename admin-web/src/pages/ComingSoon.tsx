interface ComingSoonProps {
  title: string;
}

export function ComingSoon({ title }: ComingSoonProps) {
  return (
    <div>
      <h1>{title}</h1>
      <p>This section lands in a future sprint.</p>
    </div>
  );
}
