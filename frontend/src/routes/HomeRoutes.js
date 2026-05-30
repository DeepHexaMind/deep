/*
 ** Author: Santosh Kumar Dash
 ** Author URL: http://santoshdash.epizy.com/
 ** Github URL: https://github.com/quintuslabs/overfitted
 */

import React, { Component } from "react";
import { Redirect } from "react-router-dom";

// Layout Types
import BaseLayout from "../layouts/BaseLayout";

// Route Views
import Home from "../views/Home/Home";
import SingleProductContainer from "../views/Product/SingleProductContainer";
import CategoryContainer from "../views/Category/CategoryContainer";
import ProductDetail from "../views/ProductDetail";
import CategoryPage from "../views/CategoryPage";
import MorphoQuiz from "../components/MorphoQuiz/MorphoQuiz";
import RecoPack from "../components/RecoPack/RecoPack";

var routes = [
  {
    path: "/overfitted",
    exact: true,
    layout: BaseLayout,
    component: Home,
  },

  {
    path: "/home",
    layout: BaseLayout,
    component: () => <Redirect to="/overfitted" />,
  },
  {
    path: "/overfitted/single-product/:id",
    layout: BaseLayout,
    component: SingleProductContainer,
  },
  {
    path: "/overfitted/shops/:category",
    layout: BaseLayout,
    component: CategoryContainer,
  },
  {
    path: "/overfitted/product/:id",
    layout: BaseLayout,
    component: ProductDetail,
  },
  {
    path: "/overfitted/category/:name",
    layout: BaseLayout,
    component: CategoryPage,
  },
  {
    path: "/overfitted/morphologie",
    exact: true,
    layout: BaseLayout,
    component: MorphoQuiz,
  },
  {
    path: "/overfitted/tenues",
    exact: true,
    layout: BaseLayout,
    component: RecoPack,
  },
];

export default routes;
