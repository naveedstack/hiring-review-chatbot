export function SuggestedQuestions({
  questions,
  onPick,
}: {
  questions: string[];
  onPick: (question: string) => void;
}) {
  return (
    <div className="flex flex-wrap items-center gap-xs">
      <span className="font-label text-label-md text-text-muted mr-xs">Suggested:</span>
      {questions.map((question) => (
        <button
          key={question}
          type="button"
          onClick={() => onPick(question)}
          className="px-md py-xs rounded-full bg-surface border border-border hover:border-action font-body text-body-sm text-on-surface"
        >
          {question}
        </button>
      ))}
    </div>
  );
}
