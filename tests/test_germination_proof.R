# Independent checks of the published nursery contrast calculations.
# Run from the repository root after catalogue.R --germination-evidence.
source("scripts/04-analysis/catalogue.R")
load_project_library()
record <- jsonlite::read_json(file.path(catalogue_build_dir(), "germination-evidence.json"))
b <- readRDS("data/processed/tlv_analysis_ready.rds")$germination_batches
x <- data.frame(crop=public_crop(b$species_group), entry=b$entry_name,
  setting=paste(b$location, b$season), n=b$seeds_sown, events=b$final_recorded_germinated)
fit <- function(z) {
  m <- glm(events/n ~ factor(setting) + factor(entry), weights=n, family=quasibinomial, data=z)
  reduced <- glm(events/n ~ factor(setting), weights=n, family=quasibinomial, data=z)
  q <- df.residual(reduced) - df.residual(m)
  f <- (deviance(reduced) - deviance(m))/q/summary(m)$dispersion
  list(model=m, p=pf(f,q,df.residual(m),lower.tail=FALSE))
}
names <- names(record$model$contrasts)
groups <- split(x,x$crop)[names]
fits <- lapply(groups,fit)
expected <- unlist(record$model$adjusted)
actual <- p.adjust(vapply(fits,function(f)f$p,0),"holm")
stopifnot(max(abs(actual[names(expected)]-expected))<1e-10)
deletion <- p.adjust(vapply(groups,function(z)fit(z[z$setting!="Essunza 2",])$p,0),"holm")
stopifnot(max(abs(deletion-vapply(record$model$sensitivity,function(z)z[["Essunza 2"]],0)))<1e-10)
for(crop in names) {
  m <- fits[[crop]]$model
  z <- groups[[crop]]
  rows <- record$model$contrasts[[crop]]
  design <- expand.grid(setting=sort(unique(z$setting)),entry=sort(unique(z$entry)))
  matrix <- model.matrix(~factor(setting)+factor(entry),design)
  beta <- coef(m)
  average <- function(coef,entry) mean(plogis(matrix[design$entry==entry,,drop=FALSE]%*%coef))
  t <- qt(1-.05/(2*length(rows)),df.residual(m))
  for(row in rows) {
    fn <- function(v) average(v,row[["First entry"]])-average(v,row[["Second entry"]])
    estimate <- fn(beta)
    step <- diag(length(beta))*1e-5
    gradient <- vapply(seq_along(beta),function(k)(fn(beta+step[,k])-fn(beta-step[,k]))/(2e-5),0)
    se <- sqrt(drop(t(gradient)%*%vcov(m)%*%gradient))
    calculated <- sprintf("%+.1f",100*c(estimate,estimate-t*se,estimate+t*se))
    stopifnot(identical(calculated,unlist(row[3:5],use.names=FALSE)))
  }
}
message("Independent model check passed: six Holm tests, six omission sensitivities and all 124 estimates and confidence limits.")
