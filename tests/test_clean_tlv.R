# Focused edge/negative checks for scientific derivations and metadata guards.
# Run: Rscript --vanilla tests/test_clean_tlv.R from the checkout root.
source("scripts/03-harmonise/clean_tlv.R")
fails <- function(expr) {
  caught<-FALSE
  tryCatch(force(expr),error=function(e)caught<<-TRUE)
  stopifnot(caught)
}

# Zero germination is allowed by the executable form constraint. Conditional
# timing is undefined; an all-sown threshold is unreached, never the last day.
z<-germ_metrics(1:3,c(0,0,0),10,0,3)
stopifnot(z$batch$final_recorded_fraction==0,is.na(z$batch$mean_recorded_germination_day),
  z$batch$t50_sown_status=="unreached",z$batch$t50_recorded_status=="undefined_no_events",
  is.na(z$batch$t50_sown_right_day),is.na(z$batch$synchrony_z))

# Irregular observations retain the crossing interval; no invented daily count
# or linear interpolation is substituted.
z<-germ_metrics(c(1L,3L,6L),c(0L,2L,5L),10L,3L,6L)
stopifnot(!z$batch$complete_daily_grid,z$batch$t50_sown_left_day==3L,
  z$batch$t50_sown_right_day==6L,identical(z$days$new_germinated,c(0L,2L,3L)),
  abs(z$batch$mean_recorded_germination_day-4.8)<1e-12)
fails(germ_metrics(1:3,c(0,4,3),10,2,3))
fails(germ_metrics(1:2,c(0,11),10,2,2))
fails(germ_metrics(1:2,c(0,1),0,2,2))
fails(germ_metrics(c(1,1),c(0,1),10,1,1))

# Source-approved first-day disagreement preserves both representations.
z<-germ_metrics(1:4,c(0,0,25,76),81,2,4)
stopifnot(z$batch$first_day_declared==2L,z$batch$first_positive_curve_day==3L,
  z$batch$first_day_disagrees,abs(z$batch$final_recorded_fraction-76/81)<1e-12,
  abs(z$batch$mean_recorded_germination_day-279/76)<1e-12)

# One sample never creates a sample SD/IQR. An unobserved trait is not zero.
stopifnot(is.na(numeric_summary(3)["sd"]),is.na(numeric_summary(3)["iqr"]),
  numeric_summary(c(NA,NA))["n_valid"]==0,is.na(numeric_summary(c(NA,NA))["mean"]),
  numeric_summary(1:4)["q1"]==1.75)

# Atomic labels and literal None survive. Separators alone never define codes.
stopifnot(identical(selection_tokens("Brown and tan",c("Brown and tan","Black"),TRUE),"Brown and tan"),
  identical(selection_tokens("Grey black, Cream",c("Grey black","Cream"),TRUE),c("Grey black","Cream")),
  identical(selection_tokens("None",c("None","Curved")),"None"))
fails(selection_tokens("Grey, Black",c("Grey black","Cream"),TRUE))
fails(selection_tokens("Black, Black",c("Black","Cream"),TRUE))
fails(selection_tokens("A, B",c("A, B","C"),TRUE))
fails(predicate("selected(${x}, 'A')",function(n)"A"))
stopifnot(predicate("${x} = 'A' and (${n} > 0 or ${n} = 0)",function(n)if(n=="x")"A" else "2"))

# A new or missing dictionary variable must fail, not silently lose coverage.
e<-new_state();e$tables<-list(example=data.frame(value=1))
fails(dictionary_objects(e))
define(e,"example","value","Value","double")
define(e,"example","orphan","Not delivered","double")
fails(dictionary_objects(e))

# Fail the second installation after a preceding artifact has been replaced.
# Exercise rollback only inside this explicitly named task-owned temp fixture.
fixture<-tempfile("tlv-transaction-test-");dir.create(fixture)
newdir<-file.path(fixture,"new");olddir<-file.path(fixture,"old");dir.create(newdir);dir.create(olddir)
staged<-file.path(newdir,paste0(1:3,".txt"));dest<-file.path(olddir,paste0(1:3,".txt"))
for(i in 1:3){writeLines(paste("new",i),staged[i]);writeLines(paste("old",i),dest[i])}
before<-vapply(dest,sha,"");calls<-0L
rename_once_fails<-function(from,to){calls<<-calls+1L;if(calls==4L)FALSE else file.rename(from,to)}
fails(install_artifacts(staged,dest,file.path(fixture,"backup"),rename_once_fails))
stopifnot(calls==6L,identical(before,vapply(dest,sha,"")),!file.exists(file.path(fixture,"backup/RECOVERY_REQUIRED")))
stopifnot(startsWith(normalizePath(fixture,winslash="/"),paste0(normalizePath(tempdir(),winslash="/"),"/tlv-transaction-test-")))
unlink(fixture,recursive=TRUE)
cat("PASS: germination, missingness, sample size, choice parsing, predicate grammar, dictionary guards and output rollback\n")
