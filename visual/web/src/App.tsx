import { useEffect, useState, type FormEvent } from "react";
import CheckCircleOutlineIcon from "@mui/icons-material/CheckCircleOutline";
import ErrorOutlineIcon from "@mui/icons-material/ErrorOutline";
import PlayArrowIcon from "@mui/icons-material/PlayArrow";
import {
  Alert,
  Box,
  Button,
  Container,
  Grid,
  LinearProgress,
  Paper,
  Stack,
  Typography,
} from "@mui/material";
import { ActionForm } from "./ActionForm";
import {
  fetchActions,
  runAction,
  type ActionDef,
  type FieldValues,
  type RunResult,
} from "./api";

function buildDefaults(action: ActionDef): FieldValues {
  const defaults: FieldValues = {};
  for (const field of action.fields) {
    defaults[field.name] = field.kind === "flag" ? false : "";
  }
  return defaults;
}

export function App() {
  const [actions, setActions] = useState<ActionDef[]>([]);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [values, setValues] = useState<FieldValues>({});
  const [running, setRunning] = useState(false);
  const [result, setResult] = useState<(RunResult & { actionId: string }) | null>(null);

  useEffect(() => {
    fetchActions()
      .then((list) => {
        setActions(list);
        if (list.length > 0) {
          setSelectedId(list[0].id);
          setValues(buildDefaults(list[0]));
        }
      })
      .catch((err: unknown) => {
        const message =
          err instanceof Error ? err.message : "Could not load actions.";
        setLoadError(message);
      });
  }, []);

  const selected = actions.find((a) => a.id === selectedId) ?? null;

  function selectAction(action: ActionDef) {
    setSelectedId(action.id);
    setValues(buildDefaults(action));
    setResult(null);
  }

  function handleFieldChange(name: string, value: string | boolean) {
    setValues((prev) => ({ ...prev, [name]: value }));
  }

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    if (!selected || running) return;

    setRunning(true);
    setResult(null);
    try {
      const outcome = await runAction(selected.id, values);
      setResult({ ...outcome, actionId: selected.id });
    } catch (err: unknown) {
      const message = err instanceof Error ? err.message : "Request failed.";
      setResult({ ok: false, exitCode: null, output: "", error: message, actionId: selected.id });
    } finally {
      setRunning(false);
    }
  }

  return (
    <Container maxWidth="lg" sx={{ py: 4 }}>
      <Typography variant="h4" component="h1" gutterBottom>
        Visual Extractor
      </Typography>

      {loadError && (
        <Alert severity="warning" icon={<ErrorOutlineIcon />} sx={{ mb: 3 }}>
          {loadError}
        </Alert>
      )}

      <Grid container spacing={3}>
        <Grid item xs={12} md={4}>
          <Stack spacing={1.5}>
            {actions.map((action) => {
              const isSelected = action.id === selectedId;
              return (
                <Button
                  key={action.id}
                  variant={isSelected ? "contained" : "outlined"}
                  aria-pressed={isSelected}
                  size="large"
                  onClick={() => selectAction(action)}
                  sx={{
                    justifyContent: "flex-start",
                    textAlign: "left",
                    py: 2,
                    px: 2.5,
                    textTransform: "none",
                  }}
                >
                  <Box>
                    <Typography variant="subtitle1" fontWeight={600}>
                      {action.title}
                    </Typography>
                    <Typography
                      variant="body2"
                      color={isSelected ? "inherit" : "text.secondary"}
                    >
                      {action.help}
                    </Typography>
                  </Box>
                </Button>
              );
            })}
          </Stack>
        </Grid>

        <Grid item xs={12} md={8}>
          {selected && (
            <Paper variant="outlined" sx={{ p: 3 }}>
              <Stack spacing={3} component="form" onSubmit={handleSubmit}>
                <Box>
                  <Typography variant="h6">{selected.title}</Typography>
                  <Typography variant="body2" color="text.secondary">
                    {selected.help}
                  </Typography>
                </Box>

                <ActionForm
                  action={selected}
                  values={values}
                  onChange={handleFieldChange}
                />

                <Box>
                  <Button
                    type="submit"
                    variant="contained"
                    size="large"
                    disabled={running}
                    startIcon={<PlayArrowIcon />}
                  >
                    Run
                  </Button>
                </Box>

                {running && (
                  <Stack spacing={1}>
                    <LinearProgress />
                    <Typography variant="body2" color="text.secondary">
                      This can take a few minutes.
                    </Typography>
                  </Stack>
                )}

                {result && result.actionId === selected.id && (
                  <Stack spacing={2}>
                    <Alert
                      severity={result.ok ? "info" : "warning"}
                      icon={
                        result.ok ? (
                          <CheckCircleOutlineIcon />
                        ) : (
                          <ErrorOutlineIcon />
                        )
                      }
                    >
                      {result.ok
                        ? "Done"
                        : result.error
                          ? `Failed: ${result.error}`
                          : "Failed"}
                    </Alert>

                    {result.output && (
                      <Box
                        component="pre"
                        sx={{
                          fontFamily: "monospace",
                          fontSize: "0.875rem",
                          whiteSpace: "pre-wrap",
                          wordBreak: "break-word",
                          overflow: "auto",
                          maxHeight: 360,
                          p: 2,
                          m: 0,
                          bgcolor: "background.default",
                          borderRadius: 1,
                          border: 1,
                          borderColor: "divider",
                        }}
                      >
                        {result.output}
                      </Box>
                    )}
                  </Stack>
                )}
              </Stack>
            </Paper>
          )}
        </Grid>
      </Grid>
    </Container>
  );
}
