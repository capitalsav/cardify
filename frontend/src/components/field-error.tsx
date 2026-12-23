/**
 * Validation messages under a form field. Give the input
 * aria-describedby={id} so screen readers read them with the field.
 */
export function FieldError({ id, messages }: { id: string; messages?: string[] }) {
  if (!messages?.length) {
    return null;
  }
  return (
    <p id={id} role="alert" className="text-sm text-destructive">
      {messages.join(" ")}
    </p>
  );
}
